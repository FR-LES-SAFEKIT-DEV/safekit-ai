# Copyright 2026 Eviden
import gc
import os
import shutil
import sqlite3
import stat
import tempfile
import threading
import zipfile
from contextlib import closing, contextmanager
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Iterator
from urllib.parse import urlsplit

import httpx
from chromadb import PersistentClient
from chromadb.api.client import Client
from chromadb.api.models.Collection import Collection


MEMORY_COLLECTION = "SKmcp_longterm_memory"


def _open_client(path: Path) -> Client:
    client = PersistentClient(str(path))
    if not isinstance(client, Client):
        raise RuntimeError("The Chroma persistent client does not support safe closing")
    return client


def _extract_archive(source: str, workdir: Path) -> Path:
    parsed = urlsplit(source)
    if parsed.scheme in ("http", "https"):
        archive = workdir / "download.zip"
        with httpx.stream("GET", source, follow_redirects=True, timeout=60) as response:
            response.raise_for_status()
            with archive.open("wb") as target:
                for chunk in response.iter_bytes():
                    target.write(chunk)
    elif parsed.scheme and not (len(parsed.scheme) == 1 and source[1:2] == ":"):
        raise ValueError(f"Unsupported archive source scheme: {parsed.scheme}")
    else:
        archive = Path(source)

    extracted = workdir / "extracted"
    extracted.mkdir()
    roots: set[str] = set()
    paths: set[tuple[str, ...]] = set()
    with zipfile.ZipFile(archive) as zf:
        for entry in zf.infolist():
            name = entry.filename
            path = PurePosixPath(name)
            windows_path = PureWindowsPath(name)
            parts = path.parts
            mode = entry.external_attr >> 16
            kind = stat.S_IFMT(mode)
            if (
                not name
                or "\\" in name
                or path.is_absolute()
                or windows_path.is_absolute()
                or windows_path.drive
                or ":" in name
                or (os.name == "nt" and any(os.path.isreserved(part) for part in parts))
                or any(part in (".", "..") for part in name.split("/"))
                or kind not in (0, stat.S_IFREG, stat.S_IFDIR)
                or (kind == stat.S_IFDIR) != entry.is_dir() and kind != 0
            ):
                raise ValueError(f"Unsafe ZIP entry: {name!r}")
            if not parts or (len(parts) == 1 and not entry.is_dir()):
                raise ValueError("ZIP must contain a single top-level database directory")
            key = tuple(part.casefold() for part in parts)
            if key in paths:
                raise ValueError(f"Duplicate ZIP entry: {name!r}")
            paths.add(key)
            roots.add(parts[0])
            if len(roots) > 1:
                raise ValueError("ZIP must contain a single top-level database directory")
            target = extracted.joinpath(*parts)
            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(entry) as src, target.open("xb") as dst:
                    shutil.copyfileobj(src, dst)

    if len(roots) != 1:
        raise ValueError("ZIP must contain a single top-level database directory")
    database = extracted / roots.pop()
    sqlite_file = database / "chroma.sqlite3"
    if not sqlite_file.is_file():
        raise ValueError("Archive does not contain chroma.sqlite3 in the database directory")
    with closing(sqlite3.connect(sqlite_file.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        result = db.execute("PRAGMA integrity_check").fetchone()
        if result != ("ok",):
            raise ValueError(f"Invalid Chroma SQLite database: {result}")
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"collections", "segments", "migrations"} <= tables:
            raise ValueError("Archive is not a Chroma database")
    return database


def _merge_memory(current: Client, imported: Client) -> None:
    current_names = {collection.name for collection in current.list_collections()}
    if MEMORY_COLLECTION not in current_names:
        return
    old = current.get_collection(MEMORY_COLLECTION, embedding_function=None)
    imported_names = {collection.name for collection in imported.list_collections()}
    if MEMORY_COLLECTION in imported_names:
        new = imported.get_collection(MEMORY_COLLECTION, embedding_function=None)
        if not _compatible_memory_configuration(old, new, allow_missing_keys=True):
            raise ValueError("The archived memory collection has an incompatible configuration")
        if old.metadata != new.metadata:
            if old.metadata is None:
                raise ValueError("The archived memory collection has incompatible metadata")
            new.modify(metadata=old.metadata)
    else:
        new = imported.create_collection(
            MEMORY_COLLECTION,
            metadata=old.metadata,
            schema=old.schema,
            configuration=old.configuration,
            embedding_function=None,
        )
        if not _compatible_memory_configuration(old, new):
            raise ValueError("The memory collection configuration could not be preserved")

    batch_size = min(current.get_max_batch_size(), imported.get_max_batch_size())
    offset = 0
    while True:
        records = old.get(
            limit=batch_size,
            offset=offset,
            include=["embeddings", "documents", "metadatas", "uris"],
        )
        if not records["ids"]:
            break
        existing_ids = new.get(ids=records["ids"], include=[])["ids"]
        if existing_ids:
            new.delete(ids=existing_ids)
        for index, record_id in enumerate(records["ids"]):
            embeddings = records["embeddings"]
            documents = records["documents"]
            metadatas = records["metadatas"]
            uris = records["uris"]
            embedding = embeddings[index] if embeddings is not None else None
            document = documents[index] if documents is not None else None
            metadata = metadatas[index] if metadatas is not None else None
            uri = uris[index] if uris is not None else None
            new.add(
                ids=[record_id],
                embeddings=[embedding] if embedding is not None else None,
                documents=[document] if document is not None else None,
                metadatas=[metadata] if metadata is not None else None,
                uris=[uri] if uri is not None else None,
            )
        offset += len(records["ids"])
    new = imported.get_collection(MEMORY_COLLECTION, embedding_function=None)
    if not _compatible_memory_configuration(old, new):
        raise ValueError("The memory collection schema could not be preserved")


def _compatible_memory_configuration(
    old: Collection, new: Collection, allow_missing_keys: bool = False,
) -> bool:
    if old.configuration_json != new.configuration_json:
        return False
    old_schema = old.schema
    new_schema = new.schema
    if old_schema is None or new_schema is None:
        return old_schema is None and new_schema is None
    old_json = old_schema.serialize_to_json()
    new_json = new_schema.serialize_to_json()
    old_keys = old_json.pop("keys", {})
    new_keys = new_json.pop("keys", {})
    if old_json != new_json:
        return False
    return all(
        (allow_missing_keys and key not in new_keys) or new_keys.get(key) == value
        for key, value in old_keys.items()
    )


class DatabaseManager:
    def __init__(self, path: Path, startup_source: str | None = None):
        if path.is_symlink():
            raise ValueError(f"Database path must not be a symbolic link: {path}")
        self.path = path.resolve()
        self._lock = threading.RLock()
        self._client = None
        if self.path.exists() and not self.path.is_dir():
            raise ValueError(f"Database path is not a directory: {self.path}")
        if startup_source is None or self.path.exists():
            self._client = _open_client(self.path)
        if startup_source is not None:
            try:
                self.replace(startup_source)
            except Exception:
                if self._client is not None:
                    self._client.close()
                    self._client = None
                raise

    @contextmanager
    def access(self) -> Iterator[Client]:
        with self._lock:
            if self._client is None:
                raise RuntimeError("The Chroma database is unavailable; restart the server")
            yield self._client

    def replace(self, source: str) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        workdir = Path(tempfile.mkdtemp(prefix=".safekit-import-", dir=self.path.parent))
        retain_workdir = False
        try:
            staged = _extract_archive(source, workdir)
            with self._lock:
                imported = _open_client(staged)
                try:
                    for collection in imported.list_collections():
                        if collection.count():
                            sample = collection.get(limit=1, include=["embeddings"])
                            if sample["embeddings"] is None or not len(sample["embeddings"]):
                                raise ValueError(f"Collection {collection.name!r} has no readable embeddings")
                            collection.query(query_embeddings=sample["embeddings"], n_results=1)
                    if self._client is not None:
                        _merge_memory(self._client, imported)
                finally:
                    imported.close()
                    gc.collect()

                backup = workdir / "previous"
                had_original = self.path.exists()
                if self._client is not None:
                    self._client.close()
                    self._client = None
                    # Chroma's cyclic references can retain Windows file handles after close.
                    gc.collect()
                moved_original = False
                installed = False
                try:
                    if had_original:
                        os.replace(self.path, backup)
                        moved_original = True
                        retain_workdir = True
                    os.replace(staged, self.path)
                    installed = True
                    self._client = _open_client(self.path)
                    self._client.heartbeat()
                    retain_workdir = False
                except Exception as error:
                    try:
                        if self._client is not None:
                            self._client.close()
                            self._client = None
                            gc.collect()
                        if installed:
                            os.replace(self.path, staged)
                        if moved_original:
                            os.replace(backup, self.path)
                        if had_original:
                            self._client = _open_client(self.path)
                        retain_workdir = False
                    except Exception as rollback_error:
                        self._client = None
                        retain_workdir = True
                        raise RuntimeError(
                            f"Database replacement failed ({error}); rollback failed ({rollback_error}). "
                            f"Import files and recovery backup, if available: {workdir}"
                        ) from rollback_error
                    raise
        finally:
            if not retain_workdir:
                shutil.rmtree(workdir)
