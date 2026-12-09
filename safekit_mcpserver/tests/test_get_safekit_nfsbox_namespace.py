# Copyright 2026 Eviden
from pathlib import Path
import shutil
import uuid
import zipfile

import pytest
from fastmcp.client import Client
from fastmcp.client.transports import FastMCPTransport
from fastmcp.exceptions import ToolError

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
    """Return the first text content item (handles both TextContent and EmbeddedResource)."""
    content = getattr(result, "content", None)
    if not content:
        raise ValueError(f"Empty result content: {result}")
    item = content[0]
    # EmbeddedResource (returned by File)
    resource = getattr(item, "resource", None)
    if resource is not None:
        text = getattr(resource, "text", None)
        if text is not None:
            return text
    # TextContent
    text = getattr(item, "text", None)
    if text is not None:
        return text
    raise ValueError(f"No text found on content item: {item}")


# Minimal nfsbox content: root dir + one child file
# Root entry: no parent_fh
# Child entry: parent_fh references root's local_fh
NFSBOX_CONTENT = """\
AAAAAAAAAAAAAAAA  valid=1 remote_fh_generation=1 local_fh_valid=1 name=C:\\ mode=6 local_fh={len=c data=0001000000000000000001AA} parent_fh={len=c data=}
BBBBBBBBBBBBBBBB  valid=1 remote_fh_generation=1 local_fh_valid=1 name=readme.txt mode=6 local_fh={len=c data=0002000000000000000002BB} remote_fh={len=c data=857889e6e312020000000800} parent_fh={len=c data=0001000000000000000001AA}
"""


async def test_get_safekit_nfsbox_namespace_returns_processed_output(
    main_mcp_client: Client[FastMCPTransport],
):
    snapshot_name = f"snapshot_test_{uuid.uuid4().hex}.zip"
    try:
        with zipfile.ZipFile(snapshot_name, "w") as zf:
            zf.writestr("dump/nfsbox", NFSBOX_CONTENT)

        session_id = await _create_session(main_mcp_client)
        result = await main_mcp_client.call_tool(
            "get_safekit_snapshot_nfsbox_namespace",
            {"zipfilename": snapshot_name, "filepath": "dump/nfsbox", "session_id": session_id},
        )

        text = _extract_text(result)
        print(f"namespace result={text!r}")

        assert isinstance(text, str)
        # Output should contain the resolved path with the file name
        assert "readme.txt" in text
        # Output should contain the separator
        assert "**********" in text
    finally:
        Path(snapshot_name).unlink(missing_ok=True)
        shutil.rmtree("snapshot", ignore_errors=True)


async def test_get_safekit_nfsbox_namespace_no_nfsbox_file(
    main_mcp_client: Client[FastMCPTransport],
):
    """When the ZIP has no nfsbox file, the tool raises an error."""
    snapshot_name = f"snapshot_test_{uuid.uuid4().hex}.zip"
    try:
        with zipfile.ZipFile(snapshot_name, "w") as zf:
            zf.writestr("logs/module.log", "some log data")

        session_id = await _create_session(main_mcp_client)
        with pytest.raises(ToolError, match="No nfsbox file found"):
            await main_mcp_client.call_tool(
                "get_safekit_snapshot_nfsbox_namespace",
                {"zipfilename": snapshot_name, "filepath": "", "session_id": session_id},
            )
    finally:
        Path(snapshot_name).unlink(missing_ok=True)
        shutil.rmtree("snapshot", ignore_errors=True)


async def test_get_safekit_nfsbox_namespace_empty_namespace(
    main_mcp_client: Client[FastMCPTransport],
):
    """When the nfsbox file has no parseable entries, the tool raises an error."""
    snapshot_name = f"snapshot_test_{uuid.uuid4().hex}.zip"
    try:
        # Content that won't match the regex (no hex address lines)
        with zipfile.ZipFile(snapshot_name, "w") as zf:
            zf.writestr("dump/nfsbox", "this is not a valid nfsbox content\n")

        session_id = await _create_session(main_mcp_client)
        with pytest.raises(ToolError, match="namespace"):
            await main_mcp_client.call_tool(
                "get_safekit_snapshot_nfsbox_namespace",
                {"zipfilename": snapshot_name, "filepath": "dump/nfsbox", "session_id": session_id},
            )
    finally:
        Path(snapshot_name).unlink(missing_ok=True)
        shutil.rmtree("snapshot", ignore_errors=True)
