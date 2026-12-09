# Copyright 2026 Eviden
import json
import os
from contextlib import nullcontext
from unittest.mock import MagicMock, patch

import pytest
from fastmcp.client import Client
from fastmcp.client.transports import FastMCPTransport

from safekit_mcpserver.mcpserver import mcp

SAMPLE_START_RESPONSE = {
    "moduleName": "mirror",
    "action": "start",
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


async def test_start_safekit_module_returns_json(main_mcp_client: Client[FastMCPTransport]):
    """When no node is provided, control_safekit_module(start) targets the current-node endpoint and returns JSON."""
    use_mock = os.getenv("SAFEKIT_TEST_MOCK_RESPONSE", "1") == "1"

    mock_response = MagicMock()
    mock_response.json.return_value = SAMPLE_START_RESPONSE
    mock_response.raise_for_status.return_value = None

    patch_ctx = patch(
        "safekit_mcpserver.restapi_tools.httpx.post",
        return_value=mock_response,
    ) if use_mock else nullcontext(None)

    with patch_ctx as mock_post:
        result = await main_mcp_client.call_tool(
            "control_safekit_module", {"moduleName": "mirror", "action": "start"}
        )

        if use_mock:
            mock_post.assert_called_once()
            call_args = mock_post.call_args
            assert "/api/v1.0/modules/mirror/start" in call_args.args[0]
            assert call_args.kwargs["headers"]["Accept"] == "application/json"
            assert call_args.kwargs["headers"]["Authentication"].startswith("Bearer ")

    start_response = _extract_json(result)
    print(f"start_response={start_response}")

    assert isinstance(start_response, dict)
    if use_mock:
        assert start_response["moduleName"] == "mirror"
        assert start_response["action"] == "start"
        assert start_response["status"] == "accepted"


async def test_start_safekit_module_with_node_uses_node_path(main_mcp_client: Client[FastMCPTransport]):
    """When node is provided, control_safekit_module(start) uses /api/v1.0/{node}/modules/{moduleName}/start."""
    use_mock = os.getenv("SAFEKIT_TEST_MOCK_RESPONSE", "1") == "1"

    mock_response = MagicMock()
    mock_response.json.return_value = SAMPLE_START_RESPONSE
    mock_response.raise_for_status.return_value = None

    patch_ctx = patch(
        "safekit_mcpserver.restapi_tools.httpx.post",
        return_value=mock_response,
    ) if use_mock else nullcontext(None)

    with patch_ctx as mock_post:
        result = await main_mcp_client.call_tool(
            "control_safekit_module", {"nodeName": "server0", "moduleName": "mirror", "action": "start"}
        )

        if use_mock:
            mock_post.assert_called_once()
            call_args = mock_post.call_args
            assert "/api/v1.0/nodes/server0/modules/mirror/start" in call_args.args[0]
            assert call_args.kwargs["headers"]["Accept"] == "application/json"
            assert call_args.kwargs["headers"]["Authentication"].startswith("Bearer ")

    start_response = _extract_json(result)
    print(f"start_response_with_node={start_response}")

    assert isinstance(start_response, dict)
    if use_mock:
        assert start_response["moduleName"] == "mirror"
        assert start_response["action"] == "start"
        assert start_response["status"] == "accepted"


@pytest.mark.parametrize("action", ["prim", "second"])
async def test_control_safekit_module_accepts_additional_actions(
    main_mcp_client: Client[FastMCPTransport], action: str
):
    """control_safekit_module supports the additional allowed actions prim and second."""
    use_mock = os.getenv("SAFEKIT_TEST_MOCK_RESPONSE", "1") == "1"

    mock_response = MagicMock()
    mock_response.json.return_value = {
        "moduleName": "mirror",
        "action": action,
        "status": "accepted",
    }
    mock_response.raise_for_status.return_value = None

    patch_ctx = patch(
        "safekit_mcpserver.restapi_tools.httpx.post",
        return_value=mock_response,
    ) if use_mock else nullcontext(None)

    with patch_ctx as mock_post:
        result = await main_mcp_client.call_tool(
            "control_safekit_module", {"moduleName": "mirror", "action": action}
        )

        if use_mock:
            mock_post.assert_called_once()
            call_args = mock_post.call_args
            assert f"/api/v1.0/modules/mirror/{action}" in call_args.args[0]

    control_response = _extract_json(result)
    assert isinstance(control_response, dict)
    if use_mock:
        assert control_response["moduleName"] == "mirror"
        assert control_response["action"] == action
        assert control_response["status"] == "accepted"
