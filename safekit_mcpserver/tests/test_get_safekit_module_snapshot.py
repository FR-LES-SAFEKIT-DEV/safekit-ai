# Copyright 2026 Eviden
import base64
import os
from contextlib import nullcontext
from pathlib import Path
import pytest
from unittest.mock import MagicMock, patch
from fastmcp.client import Client
from fastmcp.client.transports import FastMCPTransport

from safekit_mcpserver.mcpserver import mcp

# Minimal valid ZIP magic bytes
SAMPLE_SNAPSHOT = b"PK\x03\x04"


@pytest.fixture
async def main_mcp_client():
    mcp.enable(tags={"restapi"})
    async with Client(transport=mcp) as mcp_client:
        yield mcp_client


def _extract_resource(result):
    """Extract the embedded resource from result content."""
    content = getattr(result, "content", None)
    if not content:
        raise ValueError(f"Empty result content: {result}")
    item = content[0]
    resource = getattr(item, "resource", None)
    if resource is None:
        raise ValueError(f"No resource attribute on content item: {item}")
    return resource


async def test_get_safekit_module_snapshot_returns_content(main_mcp_client: Client[FastMCPTransport]):
    """When no node is provided, get_safekit_module_snapshot targets the current-node endpoint."""
    use_mock = os.getenv("SAFEKIT_TEST_MOCK_RESPONSE", "1") == "1"

    mock_response = MagicMock()
    mock_response.content = SAMPLE_SNAPSHOT
    mock_response.raise_for_status.return_value = None

    patch_ctx = patch(
        "safekit_mcpserver.restapi_tools.httpx.get",
        return_value=mock_response,
    ) if use_mock else nullcontext(None)

    with patch_ctx as mock_get:
        result = await main_mcp_client.call_tool(
            "get_safekit_module_snapshot", {"moduleName": "mirror"}
        )

        if use_mock:
            mock_get.assert_called_once()
            call_args = mock_get.call_args
            assert "/api/v1.0/modules/mirror/snapshot" in call_args.args[0]
            assert call_args.kwargs["headers"]["Accept"] == "application/zip"
            assert call_args.kwargs["headers"]["Authentication"].startswith("Bearer ")

    resource = _extract_resource(result)
    uri = str(resource.uri)
    print(f"snapshot resource uri={uri!r}")

    if use_mock:
        assert "snapshot_current_mirror_" in uri
        assert uri.endswith(".zip")
        blob = getattr(resource, "blob", None)
        assert blob is not None
        assert base64.b64decode(blob) == SAMPLE_SNAPSHOT
    else:
        assert uri.endswith(".zip")


async def test_get_safekit_module_snapshot_with_node_uses_node_path(main_mcp_client: Client[FastMCPTransport]):
    """When node is provided, get_safekit_module_snapshot uses /api/v1.0/{node}/modules/{moduleName}/snapshot."""
    use_mock = os.getenv("SAFEKIT_TEST_MOCK_RESPONSE", "1") == "1"

    mock_response = MagicMock()
    mock_response.content = SAMPLE_SNAPSHOT
    mock_response.raise_for_status.return_value = None

    patch_ctx = patch(
        "safekit_mcpserver.restapi_tools.httpx.get",
        return_value=mock_response,
    ) if use_mock else nullcontext(None)

    with patch_ctx as mock_get:
        result = await main_mcp_client.call_tool(
            "get_safekit_module_snapshot", {"moduleName": "mirror", "nodeName": "server0"}
        )

        if use_mock:
            mock_get.assert_called_once()
            call_args = mock_get.call_args
            assert "/api/v1.0/nodes/server0/modules/mirror/snapshot" in call_args.args[0]
            assert call_args.kwargs["headers"]["Accept"] == "application/zip"
            assert call_args.kwargs["headers"]["Authentication"].startswith("Bearer ")

    resource = _extract_resource(result)
    uri = str(resource.uri)
    print(f"snapshot_with_node resource uri={uri!r}")

    if use_mock:
        assert "snapshot_server0_mirror_" in uri
        assert uri.endswith(".zip")
        blob = getattr(resource, "blob", None)
        assert blob is not None
        assert base64.b64decode(blob) == SAMPLE_SNAPSHOT
