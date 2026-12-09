# Copyright 2026 Eviden
import sqlite3
import stat
import subprocess
import sys
import threading
import zipfile
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock, patch

import httpx
import pytest
from chromadb import PersistentClient
from fastmcp import FastMCP
from fastmcp.client import Client
from fastmcp.exceptions import ToolError

from safekit_mcpserver import database_import, querydocs_tools
from safekit_mcpserver.database_import import DatabaseManager, MEMORY_COLLECTION


def _create_database(path: Path, collection_name: str, memory: dict[str, str] | None = None):
    client = PersistentClient(str(path))
    try:
        collection = client.create_collection(collection_name, embedding_function=None)
        collection.add(ids=["doc"], documents=["documentation"], embeddings=[[1.0, 0.0]])
        if memory is not None:
            collection = client.create_collection(
                MEMORY_COLLECTION, metadata={"source": "mcpserver long term memory"},
            )
            for record_id, document in memory.items():
                collection.add(
                    ids=[record_id], documents=[document], embeddings=[[1.0, 0.0]],
                    metadatas=[{"origin": document}],
                )
    finally:
        client.close()


def _archive_database(path: Path, archive: Path):
    with zipfile.ZipFile(archive, "w") as zf:
        for file in path.rglob("*"):
            if file.is_file():
                zf.write(file, (Path("database") / file.relative_to(path)).as_posix())


@pytest.fixture
def databases(tmp_path):
    current = tmp_path / "current"
    incoming = tmp_path / "incoming"
    archive = tmp_path / "database.zip"
    _create_database(current, "old_docs", {"shared": "current", "old": "old memory"})
    _create_database(incoming, "new_docs", {"shared": "archive", "new": "new memory"})
    _archive_database(incoming, archive)
    manager = DatabaseManager(current)
    yield manager, archive
    if manager._client is not None:
        with manager.access() as client:
            client.close()


def _assert_replaced(manager: DatabaseManager):
    with manager.access() as client:
        assert {c.name for c in client.list_collections()} == {"new_docs", MEMORY_COLLECTION}
        memory = client.get_collection(MEMORY_COLLECTION, embedding_function=None)
        records = memory.get(ids=["shared", "old", "new"], include=["documents", "metadatas", "embeddings"])
        documents = dict(zip(records["ids"], records["documents"]))
        metadata = dict(zip(records["ids"], records["metadatas"]))
        assert documents == {"shared": "current", "old": "old memory", "new": "new memory"}
        assert metadata["shared"] == {"origin": "current"}
        assert records["embeddings"].shape == (3, 2)


async def test_live_import_is_opt_in_and_replaces_database(databases):
    manager, archive = databases
    disabled = FastMCP("disabled")
    querydocs_tools.register(disabled, manager)
    async with Client(transport=disabled) as client:
        assert "replace_safekit_database" not in {tool.name for tool in await client.list_tools()}

    enabled = FastMCP("enabled")
    querydocs_tools.register(enabled, manager, enable_database_import=True)
    async with Client(transport=enabled) as client:
        tools = {tool.name: tool for tool in await client.list_tools()}
        assert tools["replace_safekit_database"].annotations.destructive_hint is True
        with pytest.raises(ToolError):
            await client.call_tool("replace_safekit_database", {"source": str(archive.parent / "missing.zip")})
        await client.call_tool("replace_safekit_database", {"source": str(archive)})
        result = await client.call_tool("query_safekit_collections", {})
        assert "new_docs" in result.content[0].text
        assert "old_docs" not in result.content[0].text
    _assert_replaced(manager)


def test_import_from_url(databases):
    manager, archive = databases
    request = httpx.Request("GET", "https://example.test/database.zip")
    response = httpx.Response(200, content=archive.read_bytes(), request=request)
    with patch.object(database_import.httpx, "stream", return_value=nullcontext(response)) as stream:
        manager.replace(str(request.url))
    stream.assert_called_once_with("GET", str(request.url), follow_redirects=True, timeout=60)
    _assert_replaced(manager)


def test_import_without_archived_memory_preserves_current_memory(tmp_path):
    current = tmp_path / "current"
    incoming = tmp_path / "incoming"
    archive = tmp_path / "database.zip"
    _create_database(current, "old_docs", {"old": "old memory"})
    _create_database(incoming, "new_docs")
    _archive_database(incoming, archive)
    manager = DatabaseManager(current)
    try:
        manager.replace(str(archive))
        with manager.access() as client:
            memory = client.get_collection(MEMORY_COLLECTION, embedding_function=None)
            assert memory.metadata == {"source": "mcpserver long term memory"}
            assert memory.get(ids=["old"])["documents"] == ["old memory"]
            assert memory.query(query_embeddings=[[1.0, 0.0]], n_results=1)["ids"] == [["old"]]
    finally:
        with manager.access() as client:
            client.close()


def test_import_merges_memory_with_different_metadata_keys(tmp_path):
    current = tmp_path / "current"
    incoming = tmp_path / "incoming"
    archive = tmp_path / "database.zip"
    _create_database(current, "old_docs", {"old": "old memory"})
    _create_database(incoming, "new_docs")
    client = PersistentClient(str(incoming))
    try:
        memory = client.create_collection(
            MEMORY_COLLECTION, metadata={"source": "mcpserver long term memory"},
        )
        memory.add(ids=["new"], documents=["new memory"], embeddings=[[1.0, 0.0]])
    finally:
        client.close()
    _archive_database(incoming, archive)
    manager = DatabaseManager(current)
    try:
        manager.replace(str(archive))
        with manager.access() as client:
            memory = client.get_collection(MEMORY_COLLECTION, embedding_function=None)
            records = memory.get(ids=["old", "new"], include=["documents", "metadatas"])
            assert dict(zip(records["ids"], records["documents"])) == {
                "old": "old memory", "new": "new memory",
            }
            assert memory.get(ids=["old"])["metadatas"] == [{"origin": "old memory"}]
    finally:
        with manager.access() as client:
            client.close()


def test_startup_import_creates_missing_database(tmp_path):
    incoming = tmp_path / "incoming"
    archive = tmp_path / "database.zip"
    _create_database(incoming, "new_docs")
    _archive_database(incoming, archive)
    manager = DatabaseManager(tmp_path / "missing", startup_source=str(archive))
    try:
        with manager.access() as client:
            assert {c.name for c in client.list_collections()} == {"new_docs"}
    finally:
        with manager.access() as client:
            client.close()


def test_incompatible_memory_aborts_import(databases, tmp_path):
    manager, _ = databases
    incoming = tmp_path / "incompatible"
    archive = tmp_path / "incompatible.zip"
    _create_database(incoming, "new_docs")
    client = PersistentClient(str(incoming))
    try:
        client.create_collection(
            MEMORY_COLLECTION, metadata={"hnsw:space": "cosine"}, embedding_function=None,
        )
    finally:
        client.close()
    _archive_database(incoming, archive)
    with pytest.raises(ValueError, match="incompatible configuration"):
        manager.replace(str(archive))
    with manager.access() as client:
        assert {c.name for c in client.list_collections()} == {"old_docs", MEMORY_COLLECTION}


@pytest.mark.parametrize("entry", ["../outside", "/absolute", "database/../../outside", "other/file"])
def test_unsafe_archive_does_not_replace_database(databases, tmp_path, entry):
    manager, _ = databases
    archive = tmp_path / "bad.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("database/chroma.sqlite3", "not a database")
        zf.writestr(entry, "bad")
    with pytest.raises((ValueError, sqlite3.DatabaseError)):
        manager.replace(str(archive))
    with manager.access() as client:
        assert {c.name for c in client.list_collections()} == {"old_docs", MEMORY_COLLECTION}
    assert not (tmp_path / "outside").exists()


def test_non_chroma_database_is_rejected(databases, tmp_path):
    manager, _ = databases
    database = tmp_path / "empty.sqlite3"
    with sqlite3.connect(database):
        pass
    archive = tmp_path / "invalid.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.write(database, "database/chroma.sqlite3")
    with pytest.raises(ValueError, match="not a Chroma database"):
        manager.replace(str(archive))
    with manager.access() as client:
        assert {c.name for c in client.list_collections()} == {"old_docs", MEMORY_COLLECTION}


def test_archive_symlinks_are_rejected(databases, tmp_path):
    manager, _ = databases
    archive = tmp_path / "symlink.zip"
    link = zipfile.ZipInfo("database/link")
    link.create_system = 3
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr(link, "../outside")
    with pytest.raises(ValueError, match="Unsafe ZIP entry"):
        manager.replace(str(archive))
    with manager.access() as client:
        assert {c.name for c in client.list_collections()} == {"old_docs", MEMORY_COLLECTION}


def test_http_error_does_not_replace_database(databases):
    manager, _ = databases
    request = httpx.Request("GET", "https://example.test/missing.zip")
    response = httpx.Response(404, request=request)
    with patch.object(database_import.httpx, "stream", return_value=nullcontext(response)):
        with pytest.raises(httpx.HTTPStatusError):
            manager.replace(str(request.url))
    with manager.access() as client:
        assert {c.name for c in client.list_collections()} == {"old_docs", MEMORY_COLLECTION}


def test_activation_failure_restores_original_database(databases):
    manager, archive = databases
    real_client = database_import.PersistentClient
    failed = False

    def fail_activation(path):
        nonlocal failed
        if Path(path) == manager.path and not failed:
            failed = True
            raise RuntimeError("activation failed")
        return real_client(path)

    with patch.object(database_import, "PersistentClient", side_effect=fail_activation):
        with pytest.raises(RuntimeError, match="activation failed"):
            manager.replace(str(archive))
    with manager.access() as client:
        assert {c.name for c in client.list_collections()} == {"old_docs", MEMORY_COLLECTION}


def test_opened_database_activation_failure_restores_original(databases):
    manager, archive = databases
    real_client = database_import.PersistentClient
    failed = False

    def fail_heartbeat(path):
        nonlocal failed
        client = real_client(path)
        if Path(path) == manager.path and not failed:
            failed = True
            client.heartbeat = Mock(side_effect=RuntimeError("heartbeat failed"))
        return client

    with patch.object(database_import, "PersistentClient", side_effect=fail_heartbeat):
        with pytest.raises(RuntimeError, match="heartbeat failed"):
            manager.replace(str(archive))
    with manager.access() as client:
        assert {c.name for c in client.list_collections()} == {"old_docs", MEMORY_COLLECTION}


def test_failed_rollback_retains_recovery_backup(databases):
    manager, archive = databases
    real_replace = database_import.os.replace
    calls = 0

    def fail_install_and_rollback(source, destination):
        nonlocal calls
        calls += 1
        if calls > 1:
            raise OSError("simulated rename failure")
        real_replace(source, destination)

    with patch.object(database_import.os, "replace", side_effect=fail_install_and_rollback):
        with pytest.raises(RuntimeError, match="rollback failed"):
            manager.replace(str(archive))
    backups = list(manager.path.parent.glob(".safekit-import-*/previous/chroma.sqlite3"))
    assert len(backups) == 1
    with pytest.raises(RuntimeError, match="unavailable"):
        with manager.access():
            pass


def test_close_failure_during_rollback_retains_backup(databases):
    manager, archive = databases
    real_client = database_import.PersistentClient
    opened = []

    def fail_activation_and_close(path):
        client = real_client(path)
        if Path(path) == manager.path and not opened:
            original_close = client.close
            client.heartbeat = Mock(side_effect=RuntimeError("activation failed"))
            client.close = Mock(side_effect=RuntimeError("close failed"))
            opened.append(original_close)
        return client

    try:
        with patch.object(database_import, "PersistentClient", side_effect=fail_activation_and_close):
            with pytest.raises(RuntimeError, match="rollback failed"):
                manager.replace(str(archive))
        assert list(manager.path.parent.glob(".safekit-import-*/previous/chroma.sqlite3"))
        with pytest.raises(RuntimeError, match="unavailable"):
            with manager.access():
                pass
    finally:
        for close in opened:
            close()


def test_replacement_waits_for_active_database_operation(databases):
    manager, archive = databases
    started = threading.Event()
    finished = threading.Event()
    errors = []

    def replace():
        started.set()
        try:
            manager.replace(str(archive))
        except Exception as error:
            errors.append(error)
        finally:
            finished.set()

    with manager.access():
        thread = threading.Thread(target=replace)
        thread.start()
        assert started.wait(5)
        assert not finished.wait(0.5)
    thread.join(timeout=30)
    assert not thread.is_alive()
    assert not errors
    _assert_replaced(manager)


def test_startup_option_imports_before_server_initialization(databases):
    manager, archive = databases
    with manager.access() as client:
        client.close()
    command = [
        sys.executable, "-c",
        "from safekit_mcpserver.mcpserver import _database; "
        "print(','.join(sorted(c.name for c in _database._client.list_collections()))); "
        "_database._client.close()",
        "--chromadb-path", str(manager.path), "--import-chromadb", str(archive),
    ]
    for _ in range(2):
        result = subprocess.run(command, capture_output=True, text=True, timeout=60)
        assert result.returncode == 0, result.stderr
        assert "new_docs" in result.stdout
        assert "old_docs" not in result.stdout
    manager._client = PersistentClient(str(manager.path))
    _assert_replaced(manager)
