# Copyright 2026 Eviden
import io
import os
from pathlib import Path
import json
import shutil
import uuid
import zipfile
import pytest
from unittest.mock import patch
from fastmcp.client import Client
from fastmcp.client.transports import FastMCPTransport

from safekit_mcpserver.mcpserver import mcp


@pytest.fixture
async def main_mcp_client():
    async with Client(transport=mcp) as mcp_client:
        yield mcp_client


async def _create_session(client: Client[FastMCPTransport]) -> str:
    """Create a session and return its id."""
    result = await client.call_tool("create_session", {})
    return result.data


def _extract_json(result):
    """Parse the first text content item as JSON, or return structured_content result."""
    content = getattr(result, "content", None)
    if content:
        text = getattr(content[0], "text", None)
        if text is not None:
            return json.loads(text)
    sc = getattr(result, "structured_content", None)
    if sc is not None and "result" in sc:
        return sc["result"]
    raise ValueError(f"Cannot extract JSON from result: {result}")


def _build_zip_bytes(files: dict[str, str]) -> bytes:
    """Create an in-memory ZIP with the given {path: content} entries."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for path, content in files.items():
            zf.writestr(path, content)
    return buf.getvalue()


async def test_list_safekit_snapshot_files_all(main_mcp_client: Client[FastMCPTransport]):
    """When no moduleName is provided, list_safekit_snapshot_files returns all snapshot files in the session dir."""
    snapshot_names = [
        f"snapshot_mirror_{uuid.uuid4().hex}.zip",
        f"snapshot_replica_{uuid.uuid4().hex}.zip",
        f"snapshot_other_{uuid.uuid4().hex}.zip",
    ]
    zip_data = _build_zip_bytes({"dummy.txt": "data"})

    try:
        session_id = await _create_session(main_mcp_client)
        # Create local zip files
        for name in snapshot_names:
            Path(name).write_bytes(zip_data)

        # Process each through get_safekit_snapshot_filenames to populate session dir
        for name in snapshot_names:
            await main_mcp_client.call_tool(
                "get_safekit_snapshot_filenames", {"filename": name, "session_id": session_id}
            )

        result = await main_mcp_client.call_tool(
            "list_safekit_snapshot_files", {"session_id": session_id}
        )

        snapshot_list = _extract_json(result)
        print(f"snapshot_list={snapshot_list}")

        assert isinstance(snapshot_list, list)
        assert set(snapshot_list) >= set(snapshot_names)
    finally:
        for name in snapshot_names:
            Path(name).unlink(missing_ok=True)
        shutil.rmtree("snapshot", ignore_errors=True)


async def test_list_safekit_snapshot_files_filtered_by_module(main_mcp_client: Client[FastMCPTransport]):
    """When moduleName is provided, list_safekit_snapshot_files returns only matching snapshot files."""
    uid = uuid.uuid4().hex[:8]
    mirror_names = [
        f"snapshot_mirror_{uid}_1.zip",
        f"snapshot_mirror_{uid}_2.zip",
    ]
    other_names = [
        f"snapshot_replica_{uid}.zip",
        f"snapshot_other_{uid}.zip",
    ]
    all_names = mirror_names + other_names
    zip_data = _build_zip_bytes({"dummy.txt": "data"})

    try:
        session_id = await _create_session(main_mcp_client)
        for name in all_names:
            Path(name).write_bytes(zip_data)

        # Populate session dir
        for name in all_names:
            await main_mcp_client.call_tool(
                "get_safekit_snapshot_filenames", {"filename": name, "session_id": session_id}
            )

        result = await main_mcp_client.call_tool(
            "list_safekit_snapshot_files", {"moduleName": "mirror", "session_id": session_id}
        )

        snapshot_list = _extract_json(result)
        print(f"snapshot_list_filtered={snapshot_list}")

        assert isinstance(snapshot_list, list)
        assert set(snapshot_list) >= set(mirror_names)
        # Ensure non-mirror snapshots are excluded
        for name in other_names:
            assert name not in snapshot_list
    finally:
        for name in all_names:
            Path(name).unlink(missing_ok=True)
        shutil.rmtree("snapshot", ignore_errors=True)
