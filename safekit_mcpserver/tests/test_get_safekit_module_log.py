# Copyright 2026 Eviden
import json
import os
from contextlib import nullcontext
import pytest
from unittest.mock import MagicMock, patch
from fastmcp.client import Client
from fastmcp.client.transports import FastMCPTransport

from safekit_mcpserver.mcpserver import mcp

SAMPLE_LOG = [
    {
        "date": 1772183683965978,
        "datestr": "2026-02-27 10:14:43.965978",
        "href": "help.html#LogKey512",
        "level": "E",
        "origin": "config",
        "text": "Local state STOP NotReady\n",
    },
    {
        "date": 1772183684000000,
        "datestr": "2026-02-27 10:14:44.000000",
        "href": "help.html#LogKey100",
        "level": "I",
        "origin": "replication",
        "text": "Module mirror started\n",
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


async def test_get_safekit_module_log_returns_list(main_mcp_client: Client[FastMCPTransport]):
    use_mock = os.getenv("SAFEKIT_TEST_MOCK_RESPONSE", "1") == "1"

    mock_response = MagicMock()
    mock_response.json.return_value = SAMPLE_LOG
    mock_response.raise_for_status.return_value = None

    patch_ctx = patch(
        "safekit_mcpserver.restapi_tools.httpx.get",
        return_value=mock_response,
    ) if use_mock else nullcontext(None)

    with patch_ctx as mock_get:
        result = await main_mcp_client.call_tool(
            "get_safekit_module_log", {"moduleName": "mirror"}
        )

        if use_mock:
            mock_get.assert_called_once()
            call_args = mock_get.call_args
            assert "/api/v1.0/modules/mirror/log" in call_args.args[0]

    log = _extract_json(result)
    print(f"log={log}")

    assert isinstance(log, list)
    if use_mock:
        assert len(log) == len(SAMPLE_LOG)
        assert log[0]["level"] == "E"
        assert log[0]["origin"] == "config"
        assert log[1]["level"] == "I"
        assert log[1]["origin"] == "replication"


async def test_get_safekit_module_log_first_element(main_mcp_client: Client[FastMCPTransport]):
    mock_response = MagicMock()
    mock_response.json.return_value = SAMPLE_LOG
    mock_response.raise_for_status.return_value = None

    with patch("safekit_mcpserver.restapi_tools.httpx.get", return_value=mock_response):
        result = await main_mcp_client.call_tool(
            "get_safekit_module_log", {"moduleName": "mirror", "first_element": 1}
        )

    log = _extract_json(result)
    assert len(log) == 1
    assert log[0]["level"] == "I"
    assert log[0]["origin"] == "replication"


async def test_get_safekit_module_log_element_count(main_mcp_client: Client[FastMCPTransport]):
    mock_response = MagicMock()
    mock_response.json.return_value = SAMPLE_LOG
    mock_response.raise_for_status.return_value = None

    with patch("safekit_mcpserver.restapi_tools.httpx.get", return_value=mock_response):
        result = await main_mcp_client.call_tool(
            "get_safekit_module_log", {"moduleName": "mirror", "first_element": 0, "element_count": 1}
        )

    log = _extract_json(result)
    assert len(log) == 1
    assert log[0]["level"] == "E"
    assert log[0]["origin"] == "config"


async def test_get_safekit_module_log_multi_node(main_mcp_client: Client[FastMCPTransport]):
    """When nodeNames is provided, get_safekit_module_log queries each node and merges results sorted by date."""
    node1_log = [
        {"date": 1772183683000000, "datestr": "2026-02-27 10:14:43.000000", "level": "E", "origin": "config", "text": "node1 event\n"},
    ]
    node2_log = [
        {"date": 1772183682000000, "datestr": "2026-02-27 10:14:42.000000", "level": "I", "origin": "replication", "text": "node2 event\n"},
    ]

    def mock_get(url, **kwargs):
        resp = MagicMock()
        resp.raise_for_status.return_value = None
        if "/nodes/server1/" in url:
            resp.json.return_value = node1_log
        elif "/nodes/server2/" in url:
            resp.json.return_value = node2_log
        else:
            resp.json.return_value = []
        return resp

    with patch("safekit_mcpserver.restapi_tools.httpx.get", side_effect=mock_get) as patched:
        result = await main_mcp_client.call_tool(
            "get_safekit_module_log", {"moduleName": "mirror", "nodeNames": ["server1", "server2"]}
        )
        assert patched.call_count == 2

    log = _extract_json(result)
    assert len(log) == 2
    # Results are sorted by date (oldest first)
    assert log[0]["text"] == "node2 event\n"
    assert log[0]["nodeName"] == "server2"
    assert log[1]["text"] == "node1 event\n"
    assert log[1]["nodeName"] == "server1"


async def test_get_safekit_module_log_multi_node_with_slicing(main_mcp_client: Client[FastMCPTransport]):
    """Multi-node results support first_element and element_count after merging."""
    node1_log = [
        {"date": 3, "level": "E", "origin": "config", "text": "event3\n"},
    ]
    node2_log = [
        {"date": 1, "level": "I", "origin": "replication", "text": "event1\n"},
        {"date": 2, "level": "U", "origin": "user", "text": "event2\n"},
    ]

    def mock_get(url, **kwargs):
        resp = MagicMock()
        resp.raise_for_status.return_value = None
        if "/nodes/nodeA/" in url:
            resp.json.return_value = node1_log
        elif "/nodes/nodeB/" in url:
            resp.json.return_value = node2_log
        else:
            resp.json.return_value = []
        return resp

    with patch("safekit_mcpserver.restapi_tools.httpx.get", side_effect=mock_get):
        result = await main_mcp_client.call_tool(
            "get_safekit_module_log", {"moduleName": "mirror", "nodeNames": ["nodeA", "nodeB"], "first_element": -2}
        )

    log = _extract_json(result)
    assert len(log) == 2
    assert log[0]["text"] == "event2\n"
    assert log[1]["text"] == "event3\n"


async def test_get_safekit_module_log_start_datestr(main_mcp_client: Client[FastMCPTransport]):
    """The start parameter accepts an ISO 8601 date string and passes the converted timestamp to the API."""
    mock_response = MagicMock()
    mock_response.json.return_value = SAMPLE_LOG
    mock_response.raise_for_status.return_value = None

    with patch("safekit_mcpserver.restapi_tools.httpx.get", return_value=mock_response) as mock_get:
        result = await main_mcp_client.call_tool(
            "get_safekit_module_log", {"moduleName": "mirror", "start_datestr": "2026-02-27 10:00:00"}
        )

        mock_get.assert_called_once()
        call_args = mock_get.call_args
        params = call_args.kwargs.get("params", {})
        assert "start" in params
        assert isinstance(params["start"], int)
        assert params["start"] > 0

    log = _extract_json(result)
    assert isinstance(log, list)


async def test_get_safekit_module_log_start_date_only(main_mcp_client: Client[FastMCPTransport]):
    """The start parameter accepts a date-only string (YYYY-MM-DD)."""
    mock_response = MagicMock()
    mock_response.json.return_value = SAMPLE_LOG
    mock_response.raise_for_status.return_value = None

    with patch("safekit_mcpserver.restapi_tools.httpx.get", return_value=mock_response) as mock_get:
        result = await main_mcp_client.call_tool(
            "get_safekit_module_log", {"moduleName": "mirror", "start_datestr": "2026-02-27"}
        )

        mock_get.assert_called_once()
        call_args = mock_get.call_args
        params = call_args.kwargs.get("params", {})
        assert "start" in params
        assert isinstance(params["start"], int)

    log = _extract_json(result)
    assert isinstance(log, list)


async def test_get_safekit_module_log_start_iso_t_format(main_mcp_client: Client[FastMCPTransport]):
    """The start parameter accepts ISO 8601 with T separator."""
    mock_response = MagicMock()
    mock_response.json.return_value = SAMPLE_LOG
    mock_response.raise_for_status.return_value = None

    with patch("safekit_mcpserver.restapi_tools.httpx.get", return_value=mock_response) as mock_get:
        result = await main_mcp_client.call_tool(
            "get_safekit_module_log", {"moduleName": "mirror", "start_datestr": "2026-02-27T10:00:00"}
        )

        mock_get.assert_called_once()
        call_args = mock_get.call_args
        params = call_args.kwargs.get("params", {})
        assert "start" in params
        assert isinstance(params["start"], int)


async def test_get_safekit_module_log_start_invalid_format(main_mcp_client: Client[FastMCPTransport]):
    """An invalid start date raises a ToolError."""
    from fastmcp.exceptions import ToolError

    with pytest.raises(Exception) as exc_info:
        await main_mcp_client.call_tool(
            "get_safekit_module_log", {"moduleName": "mirror", "start_datestr": "not-a-date"}
        )
    assert "Invalid start_datestr format" in str(exc_info.value)


async def test_get_safekit_module_log_end_datestr(main_mcp_client: Client[FastMCPTransport]):
    """The end_datestr parameter passes the converted timestamp as 'end' query param to the API."""
    mock_response = MagicMock()
    mock_response.json.return_value = SAMPLE_LOG
    mock_response.raise_for_status.return_value = None

    with patch("safekit_mcpserver.restapi_tools.httpx.get", return_value=mock_response) as mock_get:
        result = await main_mcp_client.call_tool(
            "get_safekit_module_log", {"moduleName": "mirror", "end_datestr": "2026-02-27 12:00:00"}
        )

        mock_get.assert_called_once()
        call_args = mock_get.call_args
        params = call_args.kwargs.get("params", {})
        assert "end" in params
        assert isinstance(params["end"], int)
        assert params["end"] > 0

    log = _extract_json(result)
    assert isinstance(log, list)


async def test_get_safekit_module_log_start_and_end_datestr(main_mcp_client: Client[FastMCPTransport]):
    """Both start_datestr and end_datestr can be used together."""
    mock_response = MagicMock()
    mock_response.json.return_value = SAMPLE_LOG
    mock_response.raise_for_status.return_value = None

    with patch("safekit_mcpserver.restapi_tools.httpx.get", return_value=mock_response) as mock_get:
        result = await main_mcp_client.call_tool(
            "get_safekit_module_log", {"moduleName": "mirror", "start_datestr": "2026-02-27 10:00:00", "end_datestr": "2026-02-27 12:00:00"}
        )

        mock_get.assert_called_once()
        call_args = mock_get.call_args
        params = call_args.kwargs.get("params", {})
        assert "start" in params
        assert "end" in params
        assert params["start"] < params["end"]


async def test_get_safekit_module_log_end_datestr_invalid(main_mcp_client: Client[FastMCPTransport]):
    """An invalid end_datestr raises a ToolError."""
    with pytest.raises(Exception) as exc_info:
        await main_mcp_client.call_tool(
            "get_safekit_module_log", {"moduleName": "mirror", "end_datestr": "bad-date"}
        )
    assert "Invalid end_datestr format" in str(exc_info.value)
