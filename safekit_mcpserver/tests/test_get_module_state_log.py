# Copyright 2026 Eviden
import json
import os
from contextlib import nullcontext
import pytest
from unittest.mock import MagicMock, patch
from fastmcp.client import Client
from fastmcp.client.transports import FastMCPTransport

from safekit_mcpserver.mcpserver import mcp

SAMPLE_STATE_LOG = [
    {
        "attr": "NotReady",
        "category": "state",
        "date": 1772183662,
        "name": "local",
        "state": "STOP",
        "timestamp": 1772183662250681,
        "type": "SET",
    },
    {
        "attr": "Ready",
        "category": "state",
        "date": 1772183700,
        "name": "local",
        "state": "RUNNING",
        "timestamp": 1772183700123456,
        "type": "SET",
    },
]


@pytest.fixture
async def main_mcp_client():
    mcp.enable(tags={"restapi"})
    async with Client(transport=mcp) as mcp_client:
        yield mcp_client


def _extract_json(result):
    """Parse the first text content item as JSON and return it."""
    content = getattr(result, "content", None)
    if not content:
        raise ValueError(f"Empty result content: {result}")
    text = getattr(content[0], "text", None)
    if text is None:
        raise ValueError(f"No text attribute on content item: {content[0]}")
    return json.loads(text)


async def test_get_module_state_log_returns_list(main_mcp_client: Client[FastMCPTransport]):
    use_mock = os.getenv("SAFEKIT_TEST_MOCK_RESPONSE", "1") == "1"

    mock_response = MagicMock()
    mock_response.json.return_value = SAMPLE_STATE_LOG
    mock_response.raise_for_status.return_value = None

    patch_ctx = patch(
        "safekit_mcpserver.restapi_tools.httpx.get",
        return_value=mock_response,
    ) if use_mock else nullcontext(None)

    with patch_ctx as mock_get:
        result = await main_mcp_client.call_tool(
            "get_safekit_module_state_log", {"moduleName": "mirror"}
        )

        if use_mock:
            mock_get.assert_called_once()
            call_args = mock_get.call_args
            assert "/api/v1.0/modules/mirror/statelog" in call_args.args[0]

    state_log = _extract_json(result)
    print(f"state_log={state_log}")

    assert isinstance(state_log, list)
    if use_mock:
        assert len(state_log) == len(SAMPLE_STATE_LOG)
        assert state_log[0]["state"] == "STOP"
        assert state_log[0]["attr"] == "NotReady"
        assert state_log[1]["state"] == "RUNNING"


async def test_get_module_state_log_first_element(main_mcp_client: Client[FastMCPTransport]):
    mock_response = MagicMock()
    mock_response.json.return_value = SAMPLE_STATE_LOG
    mock_response.raise_for_status.return_value = None

    with patch("safekit_mcpserver.restapi_tools.httpx.get", return_value=mock_response):
        result = await main_mcp_client.call_tool(
            "get_safekit_module_state_log", {"moduleName": "mirror", "first_element": 1}
        )

    state_log = _extract_json(result)
    assert len(state_log) == 1
    assert state_log[0]["state"] == "RUNNING"
    assert state_log[0]["attr"] == "Ready"


async def test_get_module_state_log_element_count(main_mcp_client: Client[FastMCPTransport]):
    mock_response = MagicMock()
    mock_response.json.return_value = SAMPLE_STATE_LOG
    mock_response.raise_for_status.return_value = None

    with patch("safekit_mcpserver.restapi_tools.httpx.get", return_value=mock_response):
        result = await main_mcp_client.call_tool(
            "get_safekit_module_state_log", {"moduleName": "mirror", "first_element": 0, "element_count": 1}
        )

    state_log = _extract_json(result)
    assert len(state_log) == 1
    assert state_log[0]["state"] == "STOP"
    assert state_log[0]["attr"] == "NotReady"


async def test_get_module_state_log_adds_datestr(main_mcp_client: Client[FastMCPTransport]):
    """get_module_state_log generates datestr from timestamp."""
    mock_response = MagicMock()
    mock_response.json.return_value = SAMPLE_STATE_LOG
    mock_response.raise_for_status.return_value = None

    with patch("safekit_mcpserver.restapi_tools.httpx.get", return_value=mock_response):
        result = await main_mcp_client.call_tool(
            "get_safekit_module_state_log", {"moduleName": "mirror"}
        )

    state_log = _extract_json(result)
    for entry in state_log:
        assert "datestr" in entry
        assert "." in entry["datestr"]  # has microseconds


async def test_get_module_state_log_multi_node(main_mcp_client: Client[FastMCPTransport]):
    """When nodeNames is provided, get_module_state_log queries each node and merges results sorted by timestamp."""
    node1_statelog = [
        {"attr": "Ready", "category": "state", "date": 1772183700, "name": "local", "state": "PRIM", "timestamp": 1772183700000000, "type": "SET"},
    ]
    node2_statelog = [
        {"attr": "NotReady", "category": "state", "date": 1772183662, "name": "local", "state": "STOP", "timestamp": 1772183662000000, "type": "SET"},
    ]

    def mock_get(url, **kwargs):
        resp = MagicMock()
        resp.raise_for_status.return_value = None
        if "/nodes/server1/" in url:
            resp.json.return_value = node1_statelog
        elif "/nodes/server2/" in url:
            resp.json.return_value = node2_statelog
        else:
            resp.json.return_value = []
        return resp

    with patch("safekit_mcpserver.restapi_tools.httpx.get", side_effect=mock_get) as patched:
        result = await main_mcp_client.call_tool(
            "get_safekit_module_state_log", {"moduleName": "mirror", "nodeNames": ["server1", "server2"]}
        )
        assert patched.call_count == 2

    state_log = _extract_json(result)
    assert len(state_log) == 2
    # Results are sorted by timestamp (oldest first)
    assert state_log[0]["state"] == "STOP"
    assert state_log[0]["nodeName"] == "server2"
    assert state_log[1]["state"] == "PRIM"
    assert state_log[1]["nodeName"] == "server1"
    # datestr is generated
    for entry in state_log:
        assert "datestr" in entry


async def test_get_module_state_log_multi_node_with_slicing(main_mcp_client: Client[FastMCPTransport]):
    """Multi-node results support first_element and element_count after merging."""
    node1_statelog = [
        {"attr": "Ready", "category": "state", "date": 1772183700, "name": "local", "state": "PRIM", "timestamp": 3000000, "type": "SET"},
    ]
    node2_statelog = [
        {"attr": "NotReady", "category": "state", "date": 1772183662, "name": "local", "state": "STOP", "timestamp": 1000000, "type": "SET"},
        {"attr": "Transient", "category": "state", "date": 1772183680, "name": "local", "state": "WAIT", "timestamp": 2000000, "type": "SET"},
    ]

    def mock_get(url, **kwargs):
        resp = MagicMock()
        resp.raise_for_status.return_value = None
        if "/nodes/nodeA/" in url:
            resp.json.return_value = node1_statelog
        elif "/nodes/nodeB/" in url:
            resp.json.return_value = node2_statelog
        else:
            resp.json.return_value = []
        return resp

    with patch("safekit_mcpserver.restapi_tools.httpx.get", side_effect=mock_get):
        result = await main_mcp_client.call_tool(
            "get_safekit_module_state_log", {"moduleName": "mirror", "nodeNames": ["nodeA", "nodeB"], "first_element": -2}
        )

    state_log = _extract_json(result)
    assert len(state_log) == 2
    assert state_log[0]["state"] == "WAIT"
    assert state_log[1]["state"] == "PRIM"
