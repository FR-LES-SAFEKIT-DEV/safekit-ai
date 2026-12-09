# Copyright 2026 Eviden
import os
from contextlib import nullcontext
import pytest
from unittest.mock import MagicMock, patch
from fastmcp.client import Client
from fastmcp.client.transports import FastMCPTransport

from safekit_mcpserver.mcpserver import mcp

SAMPLE_USERLOG = "2026-02-27 10:14:43 mirror started\n2026-02-27 10:14:44 sync complete\n"


@pytest.fixture
async def main_mcp_client():
    mcp.enable(tags={"restapi"})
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


async def test_get_safekit_module_userlog_returns_text(main_mcp_client: Client[FastMCPTransport]):
    use_mock = os.getenv("SAFEKIT_TEST_MOCK_RESPONSE", "1") == "1"

    mock_response = MagicMock()
    mock_response.text = SAMPLE_USERLOG
    mock_response.raise_for_status.return_value = None

    patch_ctx = patch(
        "safekit_mcpserver.restapi_tools.httpx.get",
        return_value=mock_response,
    ) if use_mock else nullcontext(None)

    with patch_ctx as mock_get:
        result = await main_mcp_client.call_tool(
            "get_safekit_module_userlog", {"moduleName": "mirror", "userlogName": "userlog_2026-02-27T110142_stop_prim.ulog"}
        )

        if use_mock:
            mock_get.assert_called_once()
            call_args = mock_get.call_args
            assert "/api/v1.0/modules/mirror/userlog" in call_args.args[0]
            assert call_args.kwargs["headers"]["Accept"] == "text/plain"

    userlog = _extract_text(result)
    print(f"userlog={userlog}")

    assert isinstance(userlog, str)
    if use_mock:
        assert userlog == SAMPLE_USERLOG
