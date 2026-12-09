# Copyright 2026 Eviden
import json

import pytest
from fastmcp.client import Client
from fastmcp.client.transports import FastMCPTransport
from fastmcp.exceptions import ToolError

from safekit_mcpserver.mcpserver import mcp


@pytest.fixture
async def main_mcp_client():
    async with Client(transport=mcp) as mcp_client:
        yield mcp_client


def _extract_text(result):
    """Return the first text content item."""
    content = getattr(result, "content", None)
    if not content:
        raise ValueError(f"Empty result content: {result}")
    text = getattr(content[0], "text", None)
    if text is None:
        raise ValueError(f"No text attribute on content item: {content[0]}")
    return text


async def test_lookup_known_trace_event(main_mcp_client: Client[FastMCPTransport]):
    """A formatted trace line matching a known event returns name and description."""
    result = await main_mcp_client.call_tool(
        "lookup_safekit_nfsbox_trace_event",
        {"events": ["(debug) SYNCTIMESTAMPDIR writer event=0 timestamp=0"]},
    )
    text = _extract_text(result)
    data = json.loads(text)
    assert isinstance(data, list)
    assert len(data) == 1
    assert "name" in data[0]
    assert "TRN_SYNCTIMESTAMPDIR" in data[0]["name"]
    assert "description" in data[0]
    assert len(data[0]["description"]) > 0


async def test_lookup_known_trace_event_with_prefix(main_mcp_client: Client[FastMCPTransport]):
    """A trace line with timestamp/thread prefix is still matched."""
    result = await main_mcp_client.call_tool(
        "lookup_safekit_nfsbox_trace_event",
        {"events": ["15:56:59:393   17d4   (debug) SYNCTIMESTAMPDIR writer event=0 timestamp=0"]},
    )
    text = _extract_text(result)
    data = json.loads(text)
    assert isinstance(data, list)
    assert "name" in data[0]
    assert "TRN_SYNCTIMESTAMPDIR" in data[0]["name"]


async def test_lookup_unknown_trace_event(main_mcp_client: Client[FastMCPTransport]):
    """An unrecognised trace line returns an error entry."""
    result = await main_mcp_client.call_tool(
        "lookup_safekit_nfsbox_trace_event",
        {"events": ["this is not a real trace event at all"]},
    )
    text = _extract_text(result)
    data = json.loads(text)
    assert isinstance(data, list)
    assert len(data) == 1
    assert data[0]["error"] == "not found"


async def test_lookup_returns_dict_with_name_and_description(main_mcp_client: Client[FastMCPTransport]):
    """Verify that a matched event result contains exactly name and description keys."""
    result = await main_mcp_client.call_tool(
        "lookup_safekit_nfsbox_trace_event",
        {"events": ["Set namespaceValid=1"]},
    )
    text = _extract_text(result)
    data = json.loads(text)
    assert isinstance(data, list)
    assert set(data[0].keys()) == {"name", "description"}
    assert data[0]["name"] == "TRC_SET_NAMESPACEVALID"


async def test_lookup_multiple_events(main_mcp_client: Client[FastMCPTransport]):
    """Multiple known events are looked up in one call, preserving order."""
    result = await main_mcp_client.call_tool(
        "lookup_safekit_nfsbox_trace_event",
        {"events": [
            "Set namespaceValid=1",
            "(debug) SYNCTIMESTAMPDIR writer event=0 timestamp=0",
        ]},
    )
    text = _extract_text(result)
    data = json.loads(text)
    assert isinstance(data, list)
    assert len(data) == 2
    assert data[0]["name"] == "TRC_SET_NAMESPACEVALID"
    assert "TRN_SYNCTIMESTAMPDIR" in data[1]["name"]


async def test_lookup_multiple_events_with_unknown_raises(main_mcp_client: Client[FastMCPTransport]):
    """If any event in the list is unknown, it appears with an error entry in the result."""
    result = await main_mcp_client.call_tool(
        "lookup_safekit_nfsbox_trace_event",
        {"events": [
            "Set namespaceValid=1",
            "this is not a real trace event",
        ]},
    )
    text = _extract_text(result)
    data = json.loads(text)
    assert isinstance(data, list)
    assert len(data) == 2
    assert data[0]["name"] == "TRC_SET_NAMESPACEVALID"
    assert data[1]["error"] == "not found"
