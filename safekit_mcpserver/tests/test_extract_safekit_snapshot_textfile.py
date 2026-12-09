# Copyright 2026 Eviden
from pathlib import Path
import shutil
import uuid
import zipfile

import pytest
from fastmcp import Client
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


async def test_extract_safekit_snapshot_textfile_returns_expected_content(
    main_mcp_client: Client[FastMCPTransport],
):
    snapshot_name = f"snapshot_test_{uuid.uuid4().hex}.zip"
    internal_path = "logs/module.log"
    expected_text = "line1\nline2\n"

    try:
        with zipfile.ZipFile(snapshot_name, "w") as zf:
            zf.writestr(internal_path, expected_text)

        session_id = await _create_session(main_mcp_client)
        result = await main_mcp_client.call_tool(
            "extract_safekit_snapshot_textfile",
            {"filename": snapshot_name, "filepath": internal_path, "session_id": session_id},
        )

        extracted_text = _extract_text(result)
        print(f"extracted_text={extracted_text!r}")

        assert isinstance(extracted_text, str)
        assert extracted_text == expected_text
    finally:
        Path(snapshot_name).unlink(missing_ok=True)
        shutil.rmtree("snapshot", ignore_errors=True)


async def test_extract_safekit_snapshot_textfile_detects_latin1_encoding(
    main_mcp_client: Client[FastMCPTransport],
):
    """Non-UTF-8 content is decoded without error via charset_normalizer."""
    snapshot_name = f"snapshot_latin1_{uuid.uuid4().hex}.zip"
    internal_path = "logs/module.log"
    # Use windows-1252 (superset of latin-1) with enough text for reliable detection
    original_text = (
        "Données générales du système\n"
        "État du module : arrêté\n"
        "Vérification des paramètres réseau terminée\n"
        "Redémarrage prévu à 14h00\n"
    ) * 5
    raw_bytes = original_text.encode("windows-1252")

    try:
        with zipfile.ZipFile(snapshot_name, "w") as zf:
            zf.writestr(internal_path, raw_bytes)

        session_id = await _create_session(main_mcp_client)
        result = await main_mcp_client.call_tool(
            "extract_safekit_snapshot_textfile",
            {"filename": snapshot_name, "filepath": internal_path, "session_id": session_id},
        )

        extracted_text = _extract_text(result)
        print(f"extracted_text={extracted_text!r}")

        assert isinstance(extracted_text, str)
        assert len(extracted_text) == len(original_text)
        # Verify key ASCII portions survive any latin-1/cp1252 detection
        assert "module" in extracted_text
        assert "14h00" in extracted_text
    finally:
        Path(snapshot_name).unlink(missing_ok=True)
        shutil.rmtree("snapshot", ignore_errors=True)
