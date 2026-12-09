# Copyright 2026 Eviden
import json
from hashlib import sha256
from unittest.mock import MagicMock, patch
from contextlib import nullcontext
import os
import pytest
from fastmcp.exceptions import ToolError
from fastmcp.client import Client
from fastmcp.client.transports import FastMCPTransport

from safekit_mcpserver.mcpserver import mcp

SAMPLE_QUERY_RESULTS = {
    "ids": [["doc1", "doc2"]],
    "documents": [["SafeKit failover overview", "SafeKit module states"]],
    "metadatas": [[{"chapter": "1"}, {"chapter": "2"}]],
    "distances": [[0.11, 0.24]],
}

def _make_collection_mock(name, metadata):
    m = MagicMock(metadata=metadata)
    m.name = name
    return m

SAMPLE_COLLECTIONS = [
    _make_collection_mock("safekit-docs-82", {"source": "userguide", "version": "8.2"}),
    _make_collection_mock("safekitrefguide8.2", {"source": "refguide", "version": "8.2"}),
]


@pytest.fixture
async def main_mcp_client():
    async with Client(transport=mcp) as mcp_client:
        yield mcp_client


def _extract_json(result):
    """Parse the first text content item as JSON and return it."""
    content = getattr(result, "content", None)
    if content:
        text = getattr(content[0], "text", None)
        if text is not None:
            return json.loads(text)
    structured = getattr(result, "structured_content", None)
    if structured and "result" in structured:
        return structured["result"]
    raise ValueError(f"Empty result content: {result}")


# --- query_safekit_collections tests ---


async def test_query_safekit_collections_returns_list(main_mcp_client: Client[FastMCPTransport]):
    """query_safekit_collections returns a list of collection dicts with name and metadata."""
    use_mock = os.getenv("SAFEKIT_TEST_MOCK_RESPONSE", "0") == "1"

    patch_ctx = patch(
        "safekit_mcpserver.mcpserver._database._client.list_collections",
        return_value=SAMPLE_COLLECTIONS,
    ) if use_mock else nullcontext(None)

    with patch_ctx as mock_list:
        result = await main_mcp_client.call_tool("query_safekit_collections", {})
        if use_mock:
            mock_list.assert_called_once()

    collections = _extract_json(result)
    print(f"collections={collections}")

    assert isinstance(collections, list)
    if use_mock:
        assert len(collections) == 2
        assert collections[0]["collection_name"] == "safekit-docs-82"
        assert collections[0]["metadata"]["source"] == "userguide"
        assert collections[1]["collection_name"] == "safekitrefguide8.2"


async def test_query_safekit_collections_empty(main_mcp_client: Client[FastMCPTransport]):
    """query_safekit_collections returns an empty list when no collections exist."""
    use_mock = os.getenv("SAFEKIT_TEST_MOCK_RESPONSE", "0") == "1"

    patch_ctx = patch(
        "safekit_mcpserver.mcpserver._database._client.list_collections",
        return_value=[],
    ) if use_mock else nullcontext(None)

    with patch_ctx:
        result = await main_mcp_client.call_tool("query_safekit_collections", {})

    collections = _extract_json(result)
    if use_mock:
        assert collections == []
    else:
        assert isinstance(collections, list)


# --- query_safekit_doc tests ---


async def test_query_safekit_doc_returns_results(main_mcp_client: Client[FastMCPTransport]):
    """query_safekit_doc returns matching documents from the specified collection."""
    use_mock = os.getenv("SAFEKIT_TEST_MOCK_RESPONSE", "1") == "1"
    mock_collection = MagicMock()
    mock_collection.query.return_value = SAMPLE_QUERY_RESULTS

    patch_ctx = patch(
        "safekit_mcpserver.mcpserver._database._client.get_collection",
        return_value=mock_collection,
    ) if use_mock else nullcontext(None)

    with patch_ctx as mock_get_collection:
        result = await main_mcp_client.call_tool(
            "query_safekit_doc", {"query": "failover", "collection_name": "safekit-docs-82"}
        )
        if use_mock:
            mock_get_collection.assert_called_once_with(name="safekit-docs-82")
            mock_collection.query.assert_called_once_with(
                query_texts=["failover"], n_results=5, where=None
            )

    query_results = _extract_json(result)
    print(f"query_results={query_results}")

    assert isinstance(query_results, dict)
    if use_mock:
        assert query_results["ids"][0][0] == "doc1"
        assert query_results["documents"][0][0] == "SafeKit failover overview"


async def test_query_safekit_doc_custom_collection(main_mcp_client: Client[FastMCPTransport]):
    """query_safekit_doc with a custom name queries the specified collection."""
    use_mock = os.getenv("SAFEKIT_TEST_MOCK_RESPONSE", "1") == "1"
    mock_collection = MagicMock()
    mock_collection.query.return_value = SAMPLE_QUERY_RESULTS

    patch_ctx = patch(
        "safekit_mcpserver.mcpserver._database._client.get_collection",
        return_value=mock_collection,
    ) if use_mock else nullcontext(None)

    with patch_ctx as mock_get_collection:
        result = await main_mcp_client.call_tool(
            "query_safekit_doc", {"query": "module states", "collection_name": "safekitrefguide8.2"}
        )
        if use_mock:
            mock_get_collection.assert_called_once_with(name="safekitrefguide8.2")
            mock_collection.query.assert_called_once_with(
                query_texts=["module states"], n_results=5, where=None
            )

    query_results = _extract_json(result)
    print(f"query_results={query_results}")

    assert isinstance(query_results, dict)
    assert "ids" in query_results
    assert "documents" in query_results
    if use_mock:
        assert query_results["ids"][0][0] == "doc1"


async def test_query_safekit_doc_nbdocs(main_mcp_client: Client[FastMCPTransport]):
    """query_safekit_doc with nbdocs passes the value to collection.query n_results."""
    use_mock = os.getenv("SAFEKIT_TEST_MOCK_RESPONSE", "1") == "1"
    mock_collection = MagicMock()
    mock_collection.query.return_value = SAMPLE_QUERY_RESULTS

    patch_ctx = patch(
        "safekit_mcpserver.mcpserver._database._client.get_collection",
        return_value=mock_collection,
    ) if use_mock else nullcontext(None)

    with patch_ctx as mock_get_collection:
        result = await main_mcp_client.call_tool(
            "query_safekit_doc", {"query": "failover", "collection_name": "safekit-docs-82", "nbdocs": 3}
        )
        if use_mock:
            mock_get_collection.assert_called_once_with(name="safekit-docs-82")
            mock_collection.query.assert_called_once_with(
                query_texts=["failover"], n_results=3, where=None
            )

    query_results = _extract_json(result)
    assert isinstance(query_results, dict)


async def test_query_safekit_doc_category(main_mcp_client: Client[FastMCPTransport]):
    """query_safekit_doc with category passes a where filter to collection.query."""
    use_mock = os.getenv("SAFEKIT_TEST_MOCK_RESPONSE", "1") == "1"
    mock_collection = MagicMock()
    mock_collection.query.return_value = SAMPLE_QUERY_RESULTS

    patch_ctx = patch(
        "safekit_mcpserver.mcpserver._database._client.get_collection",
        return_value=mock_collection,
    ) if use_mock else nullcontext(None)

    with patch_ctx as mock_get_collection:
        result = await main_mcp_client.call_tool(
            "query_safekit_doc", {"query": "replication", "collection_name": "safekit-docs-82", "category": "Release Notes"}
        )
        if use_mock:
            mock_get_collection.assert_called_once_with(name="safekit-docs-82")
            mock_collection.query.assert_called_once_with(
                query_texts=["replication"], n_results=5, where={"category": "Release Notes"}
            )

    query_results = _extract_json(result)
    assert isinstance(query_results, dict)


def _extract_text(result):
    """Extract text from the first content item."""
    content = getattr(result, "content", None)
    if content:
        text = getattr(content[0], "text", None)
        if text is not None:
            return text
    structured = getattr(result, "structured_content", None)
    if structured and "result" in structured:
        return structured["result"]
    raise ValueError(f"Empty result content: {result}")


# --- forget_safekit_memories tests ---


async def test_forget_safekit_memories(main_mcp_client: Client[FastMCPTransport]):
    """forget_safekit_memories deletes the long term memory collection."""
    use_mock = os.getenv("SAFEKIT_TEST_MOCK_RESPONSE", "1") == "1"

    patch_ctx = patch(
        "safekit_mcpserver.mcpserver._database._client.delete_collection",
    ) if use_mock else nullcontext(None)

    with patch_ctx as mock_delete:
        result = await main_mcp_client.call_tool("forget_safekit_memories", {})
        if use_mock:
            mock_delete.assert_called_once_with(name="SKmcp_longterm_memory")

    text = _extract_text(result)
    assert "memory lost" in text.lower()


# --- forget_safekit_memory tests ---


async def test_forget_safekit_memory(main_mcp_client: Client[FastMCPTransport]):
    """forget_safekit_memory deletes specific documents by IDs from the long term memory collection."""
    use_mock = os.getenv("SAFEKIT_TEST_MOCK_RESPONSE", "1") == "1"
    mock_collection = MagicMock()

    patch_ctx = patch(
        "safekit_mcpserver.mcpserver._database._client.get_collection",
        return_value=mock_collection,
    ) if use_mock else nullcontext(None)

    ids_to_delete = ["id-1", "id-2"]

    with patch_ctx as mock_get_collection:
        result = await main_mcp_client.call_tool("forget_safekit_memory", {"ids": ids_to_delete})
        if use_mock:
            mock_get_collection.assert_called_once_with(name="SKmcp_longterm_memory")
            mock_collection.delete.assert_called_once_with(ids=ids_to_delete)

    text = _extract_text(result)
    assert "deleted" in text.lower()


# --- remember_safekit_info tests ---


async def test_remember_safekit_info(main_mcp_client: Client[FastMCPTransport]):
    """remember_safekit_info upserts documents into the long term memory collection."""
    use_mock = os.getenv("SAFEKIT_TEST_MOCK_RESPONSE", "1") == "1"
    mock_collection = MagicMock()

    patch_ctx = patch(
        "safekit_mcpserver.mcpserver._database._client.get_or_create_collection",
        return_value=mock_collection,
    ) if use_mock else nullcontext(None)

    docs = ["SafeKit server is on host1", "Mirror module uses port 9010"]
    expected_ids = [sha256(doc.encode()).hexdigest() for doc in docs]

    with patch_ctx as mock_get_or_create_collection:
        result = await main_mcp_client.call_tool(
            "remember_safekit_info", {"documents": docs}
        )
        if use_mock:
            mock_get_or_create_collection.assert_called_once()
            call_kwargs = mock_get_or_create_collection.call_args.kwargs
            assert call_kwargs["name"] == "SKmcp_longterm_memory"
            mock_collection.upsert.assert_called_once()
            upsert_kwargs = mock_collection.upsert.call_args.kwargs
            assert upsert_kwargs["documents"] == docs
            assert upsert_kwargs["ids"] == expected_ids

    assert _extract_json(result) == expected_ids


async def test_remember_safekit_info_rejects_empty_documents(
    main_mcp_client: Client[FastMCPTransport],
):
    """remember_safekit_info requires at least one document."""
    with pytest.raises(ToolError, match="Documents must be provided"):
        await main_mcp_client.call_tool("remember_safekit_info", {"documents": []})
