# Copyright 2026 Eviden
import io
import json
import shutil
import uuid
import zipfile
from pathlib import Path

import pytest
from fastmcp import Client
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


def _extract_text(result):
    """Return the first text content item."""
    content = getattr(result, "content", None)
    if not content:
        raise ValueError(f"Empty result content: {result}")
    text = getattr(content[0], "text", None)
    if text is None:
        raise ValueError(f"No text attribute on content item: {content[0]}")
    return text


def _extract_json(result):
    """Parse the first text content item as JSON, or return structured_content result."""
    content = getattr(result, "content", None)
    if content:
        text = getattr(content[0], "text", None)
        if text is not None:
            return json.loads(text)
    # FastMCP may return structured_content for empty/simple results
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


async def test_delete_safekit_snapshot_file_removes_cached_file(
    main_mcp_client: Client[FastMCPTransport],
):
    """After importing a snapshot via get_safekit_snapshot_filenames, delete_safekit_snapshot_file removes it."""
    snapshot_name = f"snapshot_del_{uuid.uuid4().hex}.zip"
    zip_data = _build_zip_bytes({"dummy.txt": "data"})

    try:
        Path(snapshot_name).write_bytes(zip_data)

        session_id = await _create_session(main_mcp_client)

        # Import the snapshot into the session dir (triggers _get_snapshot_zipfile + set_state)
        await main_mcp_client.call_tool(
            "get_safekit_snapshot_filenames", {"filename": snapshot_name, "session_id": session_id}
        )

        # Confirm it shows up in the listing
        result = await main_mcp_client.call_tool(
            "list_safekit_snapshot_files", {"session_id": session_id}
        )
        snapshot_list = _extract_json(result)
        assert snapshot_name in snapshot_list

        # Delete it
        result = await main_mcp_client.call_tool(
            "delete_safekit_snapshot_file", {"filename": snapshot_name, "session_id": session_id}
        )
        msg = _extract_text(result)
        print(f"delete result: {msg!r}")
        assert "Deleted" in msg

        # Confirm it no longer shows up in the listing
        result = await main_mcp_client.call_tool(
            "list_safekit_snapshot_files", {"session_id": session_id}
        )
        snapshot_list = _extract_json(result)
        assert snapshot_name not in snapshot_list
    finally:
        Path(snapshot_name).unlink(missing_ok=True)
        shutil.rmtree("snapshot", ignore_errors=True)


async def test_delete_safekit_snapshot_file_not_found(
    main_mcp_client: Client[FastMCPTransport],
):
    """Deleting a non-existent snapshot returns a 'not found' message."""
    try:
        session_id = await _create_session(main_mcp_client)
        result = await main_mcp_client.call_tool(
            "delete_safekit_snapshot_file", {"filename": "nonexistent.zip", "session_id": session_id}
        )
        msg = _extract_text(result)
        print(f"delete not-found result: {msg!r}")
        assert "not found" in msg.lower()
    finally:
        shutil.rmtree("snapshot", ignore_errors=True)
