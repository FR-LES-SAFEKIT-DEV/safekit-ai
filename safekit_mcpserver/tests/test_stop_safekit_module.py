# Copyright 2026 Eviden
import json
import os
from contextlib import nullcontext
from unittest.mock import MagicMock, patch

import pytest
from fastmcp.client import Client
from fastmcp.client.transports import FastMCPTransport

from safekit_mcpserver.mcpserver import mcp

SAMPLE_STOP_RESPONSE = {
    "moduleName": "mirror",
    "action": "stop",
    "status": "accepted",
}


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


async def test_stop_safekit_module_returns_json(main_mcp_client: Client[FastMCPTransport]):
    """When no node is provided, control_safekit_module(stop) targets the current-node endpoint and returns JSON."""
    use_mock = os.getenv("SAFEKIT_TEST_MOCK_RESPONSE", "1") == "1"

    mock_response = MagicMock()
    mock_response.json.return_value = SAMPLE_STOP_RESPONSE
    mock_response.raise_for_status.return_value = None

    patch_ctx = patch(
        "safekit_mcpserver.restapi_tools.httpx.post",
        return_value=mock_response,
    ) if use_mock else nullcontext(None)

    with patch_ctx as mock_post:
        result = await main_mcp_client.call_tool(
            "control_safekit_module", {"moduleName": "mirror", "action": "stop"}
        )

        if use_mock:
            mock_post.assert_called_once()
            call_args = mock_post.call_args
            assert "/api/v1.0/modules/mirror/stop" in call_args.args[0]
            assert call_args.kwargs["headers"]["Accept"] == "application/json"
            assert call_args.kwargs["headers"]["Authentication"].startswith("Bearer ")

    stop_response = _extract_json(result)
    print(f"stop_response={stop_response}")

    assert isinstance(stop_response, dict)
    if use_mock:
        assert stop_response["moduleName"] == "mirror"
        assert stop_response["action"] == "stop"
        assert stop_response["status"] == "accepted"


async def test_stop_safekit_module_with_node_uses_node_path(main_mcp_client: Client[FastMCPTransport]):
    """When node is provided, control_safekit_module(stop) uses /api/v1.0/{node}/modules/{moduleName}/stop."""
    use_mock = os.getenv("SAFEKIT_TEST_MOCK_RESPONSE", "1") == "1"

    mock_response = MagicMock()
    mock_response.json.return_value = SAMPLE_STOP_RESPONSE
    mock_response.raise_for_status.return_value = None

    patch_ctx = patch(
        "safekit_mcpserver.restapi_tools.httpx.post",
        return_value=mock_response,
    ) if use_mock else nullcontext(None)

    with patch_ctx as mock_post:
        result = await main_mcp_client.call_tool(
            "control_safekit_module", {"nodeName": "server0", "moduleName": "mirror", "action": "stop"}
        )

        if use_mock:
            mock_post.assert_called_once()
            call_args = mock_post.call_args
            assert "/api/v1.0/nodes/server0/modules/mirror/stop" in call_args.args[0]
            assert call_args.kwargs["headers"]["Accept"] == "application/json"
            assert call_args.kwargs["headers"]["Authentication"].startswith("Bearer ")

    stop_response = _extract_json(result)
    print(f"stop_response_with_node={stop_response}")

    assert isinstance(stop_response, dict)
    if use_mock:
        assert stop_response["moduleName"] == "mirror"
        assert stop_response["action"] == "stop"
        assert stop_response["status"] == "accepted"
