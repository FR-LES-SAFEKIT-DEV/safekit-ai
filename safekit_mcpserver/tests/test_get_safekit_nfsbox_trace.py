# Copyright 2026 Eviden
from pathlib import Path
import shutil
import uuid
import zipfile
from unittest.mock import patch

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


def _fake_safetrcdump_main(fileIn, os_server, determine_jet_lag_bool, jet_lag, fileOut):
    """Write a fake decoded trace to fileOut."""
    with open(fileOut, "w") as fo:
        fo.write("---------  dumping safeKit trace [curidx= 42 TRACESLOTS= 9999]\n")
        fo.write("\nstarttime = 2025-10-27 13:25:20\n")
        fo.write("\n15:56:53:381   (    0.000 uS) 17d4   (debug)    SYNCTIMESTAMPDIR writer event=0 timestamp=0\n")


async def test_get_safekit_nfsbox_trace_returns_decoded_trace(
    main_mcp_client: Client[FastMCPTransport],
):
    snapshot_name = f"snapshot_test_{uuid.uuid4().hex}.zip"
    try:
        # Create a ZIP with a dummy nfsbox.trc (binary content doesn't matter since we mock)
        with zipfile.ZipFile(snapshot_name, "w") as zf:
            zf.writestr("logs/nfsbox.trc", b"\x00" * 100)

        session_id = await _create_session(main_mcp_client)
        with patch(
            "safekit_mcpserver.standalone_tools.safetrcdump.main",
            side_effect=_fake_safetrcdump_main,
        ):
            result = await main_mcp_client.call_tool(
                "get_safekit_snapshot_nfsbox_trace",
                {"zipfilename": snapshot_name, "filepath": "logs/nfsbox.trc", "session_id": session_id},
            )

        text = _extract_text(result)
        print(f"trace result={text!r}")

        assert isinstance(text, str)
        assert "dumping safeKit trace" in text
        assert "SYNCTIMESTAMPDIR" in text
    finally:
        Path(snapshot_name).unlink(missing_ok=True)
        shutil.rmtree("snapshot", ignore_errors=True)


async def test_get_safekit_nfsbox_trace_no_trc_file(
    main_mcp_client: Client[FastMCPTransport],
):
    """When the ZIP has no nfsbox.trc file, the tool raises an error."""
    snapshot_name = f"snapshot_test_{uuid.uuid4().hex}.zip"
    try:
        with zipfile.ZipFile(snapshot_name, "w") as zf:
            zf.writestr("logs/module.log", "some log data")

        session_id = await _create_session(main_mcp_client)
        with pytest.raises(ToolError, match="No nfsbox.trc file found"):
            await main_mcp_client.call_tool(
                "get_safekit_snapshot_nfsbox_trace",
                {"zipfilename": snapshot_name, "filepath": "nonexistent.trc", "session_id": session_id},
            )
    finally:
        Path(snapshot_name).unlink(missing_ok=True)
        shutil.rmtree("snapshot", ignore_errors=True)


async def test_get_safekit_nfsbox_trace_passes_os_server_and_jet_lag(
    main_mcp_client: Client[FastMCPTransport],
):
    """Verify that os_server and jet_lag parameters are correctly forwarded to safetrcdump.main."""
    snapshot_name = f"snapshot_test_{uuid.uuid4().hex}.zip"
    captured_args = {}

    def _capture_main(fileIn, os_server, determine_jet_lag_bool, jet_lag, fileOut):
        captured_args["os_server"] = os_server
        captured_args["jet_lag"] = jet_lag
        captured_args["determine_jet_lag_bool"] = determine_jet_lag_bool
        # Write minimal output
        with open(fileOut, "w") as fo:
            fo.write("trace output\n")

    try:
        with zipfile.ZipFile(snapshot_name, "w") as zf:
            zf.writestr("logs/nfsbox.trc", b"\x00" * 100)

        session_id = await _create_session(main_mcp_client)
        with patch(
            "safekit_mcpserver.standalone_tools.safetrcdump.main",
            side_effect=_capture_main,
        ):
            result = await main_mcp_client.call_tool(
                "get_safekit_snapshot_nfsbox_trace",
                {
                    "zipfilename": snapshot_name,
                    "filepath": "logs/nfsbox.trc",
                    "os_server": "linux",
                    "jet_lag": 36000000000,
                    "session_id": session_id,
                },
            )

        assert captured_args["os_server"] == "linux"
        assert captured_args["jet_lag"] == 36000000000
        assert captured_args["determine_jet_lag_bool"] is False
    finally:
        Path(snapshot_name).unlink(missing_ok=True)
        shutil.rmtree("snapshot", ignore_errors=True)
