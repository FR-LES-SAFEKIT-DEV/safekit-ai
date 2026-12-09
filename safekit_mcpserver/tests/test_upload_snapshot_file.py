# Copyright 2026 Eviden
import io
import json
import shutil
import uuid
import zipfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from fastmcp.client import Client
from fastmcp.client.transports import FastMCPTransport

from safekit_mcpserver.mcpserver import mcp


@pytest.fixture
async def main_mcp_client():
    async with Client(transport=mcp) as mcp_client:
        yield mcp_client


async def _create_session(client: Client[FastMCPTransport]) -> str:
    """Create a session and return its id."""
    result = await client.call_tool("create_session", {})
    return result.data


def _extract_text(result):
    """Return the first text content item (handles both TextContent and EmbeddedResource)."""
    content = getattr(result, "content", None)
    if not content:
        raise ValueError(f"Empty result content: {result}")
    item = content[0]
    # EmbeddedResource (returned by File)
    resource = getattr(item, "resource", None)
    if resource is not None:
        text = getattr(resource, "text", None)
        if text is not None:
            return text
    # TextContent
    text = getattr(item, "text", None)
    if text is not None:
        return text
    raise ValueError(f"No text found on content item: {item}")


def _extract_json(result):
    """Parse the first text content item as JSON and return it."""
    return json.loads(_extract_text(result))


def _build_zip_bytes(files: dict[str, str]) -> bytes:
    """Create an in-memory ZIP with the given {path: content} entries and return raw bytes."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for path, content in files.items():
            zf.writestr(path, content)
    return buf.getvalue()


async def test_local_file_list_filenames(main_mcp_client: Client[FastMCPTransport]):
    """get_safekit_snapshot_filenames works with a local file path."""
    snapshot_name = f"snapshot_local_{uuid.uuid4().hex}.zip"
    internal_files = {
        "logs/module.log": "line1\nline2\n",
        "conf/config.xml": "<config/>",
    }

    try:
        Path(snapshot_name).write_bytes(_build_zip_bytes(internal_files))

        session_id = await _create_session(main_mcp_client)
        result = await main_mcp_client.call_tool(
            "get_safekit_snapshot_filenames",
            {"filename": snapshot_name, "session_id": session_id},
        )

        filenames = _extract_json(result)
        assert isinstance(filenames, list)
        assert all(isinstance(f, dict) for f in filenames)
        assert all({"name", "size", "is_dir"} <= f.keys() for f in filenames)
        assert set(f["name"] for f in filenames) == set(internal_files.keys())
    finally:
        Path(snapshot_name).unlink(missing_ok=True)
        shutil.rmtree("snapshot", ignore_errors=True)


async def test_local_file_extract_textfile(main_mcp_client: Client[FastMCPTransport]):
    """extract_safekit_snapshot_textfile works with a local file path."""
    snapshot_name = f"snapshot_local_{uuid.uuid4().hex}.zip"
    expected_text = "log line 1\nlog line 2\n"
    internal_path = "logs/module.log"

    try:
        Path(snapshot_name).write_bytes(_build_zip_bytes({internal_path: expected_text}))

        session_id = await _create_session(main_mcp_client)
        result = await main_mcp_client.call_tool(
            "extract_safekit_snapshot_textfile",
            {"filename": snapshot_name, "filepath": internal_path, "session_id": session_id},
        )

        extracted = _extract_text(result)
        assert extracted == expected_text
    finally:
        Path(snapshot_name).unlink(missing_ok=True)
        shutil.rmtree("snapshot", ignore_errors=True)


async def test_file_url_list_filenames(main_mcp_client: Client[FastMCPTransport]):
    """get_safekit_snapshot_filenames works with a file:// URL."""
    snapshot_name = f"snapshot_fileurl_{uuid.uuid4().hex}.zip"
    internal_files = {
        "logs/module.log": "data\n",
    }
    abs_path = Path(snapshot_name).resolve()

    try:
        abs_path.write_bytes(_build_zip_bytes(internal_files))
        file_url = abs_path.as_uri()

        session_id = await _create_session(main_mcp_client)
        result = await main_mcp_client.call_tool(
            "get_safekit_snapshot_filenames",
            {"filename": file_url, "session_id": session_id},
        )

        filenames = _extract_json(result)
        assert isinstance(filenames, list)
        assert all(isinstance(f, dict) for f in filenames)
        assert all({"name", "size", "is_dir"} <= f.keys() for f in filenames)
        assert set(f["name"] for f in filenames) == set(internal_files.keys())
    finally:
        abs_path.unlink(missing_ok=True)
        shutil.rmtree("snapshot", ignore_errors=True)


async def test_http_url_list_filenames(main_mcp_client: Client[FastMCPTransport]):
    """get_safekit_snapshot_filenames works with an HTTP URL (mocked)."""
    internal_files = {
        "logs/module.log": "remote log\n",
        "conf/config.xml": "<cfg/>",
    }
    zip_bytes = _build_zip_bytes(internal_files)
    test_url = "http://example.com/snapshots/snapshot_remote.zip"

    mock_response = httpx.Response(200, content=zip_bytes, request=httpx.Request("GET", test_url))

    try:
        session_id = await _create_session(main_mcp_client)
        with patch("safekit_mcpserver.standalone_tools.httpx.AsyncClient") as MockClient:
            instance = AsyncMock()
            instance.get.return_value = mock_response
            instance.__aenter__ = AsyncMock(return_value=instance)
            instance.__aexit__ = AsyncMock(return_value=False)
            MockClient.return_value = instance

            result = await main_mcp_client.call_tool(
                "get_safekit_snapshot_filenames",
                {"filename": test_url, "session_id": session_id},
            )

            instance.get.assert_called_once_with(test_url)

        filenames = _extract_json(result)
        assert isinstance(filenames, list)
        assert all(isinstance(f, dict) for f in filenames)
        assert all({"name", "size", "is_dir"} <= f.keys() for f in filenames)
        assert set(f["name"] for f in filenames) == set(internal_files.keys())
    finally:
        shutil.rmtree("snapshot", ignore_errors=True)
