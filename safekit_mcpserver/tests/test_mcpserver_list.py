# Copyright 2026 Eviden
import pytest
from fastmcp.client import Client
from fastmcp.client.transports import FastMCPTransport

from safekit_mcpserver.mcpserver import mcp

@pytest.fixture
async def main_mcp_client():
    async with Client(transport=mcp) as mcp_client:
        yield mcp_client

async def test_list_tools(main_mcp_client: Client[FastMCPTransport]):
    list_tools = await main_mcp_client.list_tools()
    print(f"list_tools={list_tools}")

    assert len(list_tools) >= 3

    tools_by_name = {tool.name: tool for tool in list_tools}
    assert tools_by_name["query_safekit_collections"].annotations.read_only_hint is True
    assert tools_by_name["remember_safekit_info"].annotations.read_only_hint is False
