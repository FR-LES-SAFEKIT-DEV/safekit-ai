# Copyright 2026 Eviden
import json
import os
from contextlib import nullcontext
import pytest
from unittest.mock import MagicMock, patch
from fastmcp.client import Client
from fastmcp.client.transports import FastMCPTransport

from safekit_mcpserver.mcpserver import mcp

SAMPLE_LEVEL = {
    "safekit": "8.2.0.0",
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


async def test_get_safekit_level(main_mcp_client: Client[FastMCPTransport]):
    use_mock = os.getenv("SAFEKIT_TEST_MOCK_RESPONSE", "1") == "1"

    mock_response = MagicMock()
    mock_response.json.return_value = SAMPLE_LEVEL
    mock_response.raise_for_status.return_value = None

    patch_ctx = patch(
        "safekit_mcpserver.restapi_tools.httpx.get",
        return_value=mock_response,
    ) if use_mock else nullcontext(None)

    with patch_ctx as mock_get:
        result = await main_mcp_client.call_tool("get_safekit_level", {})

        if use_mock:
            mock_get.assert_called_once()
            call_args = mock_get.call_args
            assert "/api/v1.0/level" in call_args.args[0]

    level_data = _extract_json(result)
    print(f"level_data={level_data}")

    assert isinstance(level_data, dict)
    assert "safekit" in level_data
    if use_mock:
        assert "8.2" in level_data["safekit"]
