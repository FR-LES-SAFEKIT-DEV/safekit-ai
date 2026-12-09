# Copyright 2026 Eviden
import sys
if sys.platform == 'linux':
    __import__('pysqlite3')
    sys.modules['sqlite3'] = sys.modules.pop('pysqlite3')
import argparse
from fastmcp import FastMCP
from pathlib import Path
import logging
import uvicorn
import os

from safekit_mcpserver import querydocs_tools, standalone_tools, restapi_tools, __version__
from safekit_mcpserver.database_import import DatabaseManager

logging.basicConfig(level=logging.INFO, stream=sys.stderr)
logger=logging.getLogger(__name__)

try:
    from safekit_jira import jira_tools
except ImportError:
    jira_tools = None
SKAPIKEY=os.getenv("SAFEKIT_APIKEY", "default_api_key")
SKURL=os.getenv("SAFEKIT_URL", "http://localhost:9010")

def _parse_options():
    parser=argparse.ArgumentParser(description="MCP server for SafeKit with ChromaDB integration")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--chromadb-path", type=str, help="Path to the ChromaDB database")
    parser.add_argument("--import-chromadb", metavar="ZIP_OR_URL", help="Replace the database from a ZIP at startup")
    parser.add_argument("--enable-database-import-tool", action="store_true", help="Enable the destructive database replacement MCP tool")
    parser.add_argument("--stdio", action="store_true", help="Run in stdio transport mode instead of HTTP")
    
    args, _ = parser.parse_known_args()
    if args.chromadb_path:
        chromadb_path = Path(args.chromadb_path)
    else:
        scriptpath=Path(__file__).resolve()
        chromadb_path = scriptpath.parent / "chroma_db"
    return chromadb_path, args.stdio, args.import_chromadb, args.enable_database_import_tool
# Initialize the Chroma client with the path to the local database

_chromadb_path, _stdio_mode, _import_source, _enable_database_import_tool = _parse_options()
_database = DatabaseManager(_chromadb_path, startup_source=_import_source)
mcp = FastMCP("SafeKitMCP", version=__version__)
mcp.enable(tags={"standalone"},only=True)
mcp.enable(names={"create_session", "end_session"}) # Needed for session management in standalone mode
    
querydocs_tools.register(mcp, _database, enable_database_import=_enable_database_import_tool)
standalone_tools.register(mcp, logger)
restapi_tools.register(mcp)
if jira_tools:
    jira_tools.register(mcp)

if SKAPIKEY == "default_api_key":
    logger.warning("No API key provided. API-related tools are disabled. To enable, set the SAFEKIT_APIKEY (and possibly SAFEKIT_URL) environment variable(s) to a valid API key / url and restart the server.")
else:
    logger.info(f"API key provided. Enabling API-related tools using endpoint URL={SKURL}.")
    mcp.enable(tags={"restapi"})

if jira_tools is not None:
    if jira_tools.JIRA_BASE_URL and jira_tools.JIRA_EMAIL and jira_tools.JIRA_API_TOKEN:
        logger.info("Jira credentials provided. Enabling Jira-related tools.")
        mcp.enable(tags={"jira"})
    else:
        logger.warning("Jira credentials not fully provided. Jira-related tools are disabled. To enable, set the JIRA_BASE_URL, JIRA_EMAIL, and JIRA_API_TOKEN environment variables and restart the server.")

def main():
    if _stdio_mode:
        logger.info(f"Starting MCP server {__version__} in stdio mode")
        mcp.run(transport="stdio")
        return

    # Start the MCP server using http(s) transport
    logger.info(f'Starting MCP server {__version__} on port 8000...')
    app = mcp.http_app()

    port = int(os.getenv("SAFEKIT_MCP_PORT", "8000"))

    certfile = os.getenv("SSL_CERTFILE")
    keyfile = os.getenv("SSL_KEYFILE")
    cafile  = os.getenv("SSL_CAFILE")

    ssl_args = {}
    if certfile and keyfile:
        ssl_args = {
            "ssl_certfile": certfile,
            "ssl_keyfile": keyfile,
        }
        if cafile:
            ssl_args["ssl_cafile"]=cafile

        logger.info(f"➡️ HTTPS enabled (cert: {certfile}, key: {keyfile})")
    else:
        logger.info("➡️ HTTPS disabled — running HTTP only")

    uvicorn.run(app,host="0.0.0.0",port=port,**ssl_args)

if __name__ == "__main__":
    main()