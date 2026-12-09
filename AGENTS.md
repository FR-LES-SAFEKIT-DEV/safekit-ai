# AGENTS.md

Guidance for AI coding agents working in this repository.

## Project overview

SafeKit MCP Agent: an MCP server that lets AI assistants query SafeKit documentation and analyze SafeKit snapshots. See [README.md](README.md) for the full layout.

| Directory            | Purpose                                                                 |
| -------------------- | ----------------------------------------------------------------------- |
| `safekit_mcpserver/` | Main uv workspace: MCP server package, tests, build scripts             |

`safekit_mcpserver/` is a **uv workspace** whose member is `safekit_embedding`
## Tooling

- **Package manager: [uv](https://docs.astral.sh/uv/)**. Always use `uv` — never `pip`, `python -m venv` or `poetry`.
  - Add a dependency: `uv add <pkg>` (dev: `uv add --dev <pkg>`), from the relevant project directory.
  - Sync the environment: `uv sync`
  - Run anything in the project env: `uv run <command>`
- **Python**: 3.14 (`requires-python = ">=3.14"`).
- **MCP framework: FastMCP 4+** (`fastmcp>=4.0.4`). Use FastMCP 4 APIs only; do not use patterns from FastMCP 1.x/2.x or the `mcp.server.fastmcp` module of the official MCP SDK.
  - Server entry point: `safekit_mcpserver/src/safekit_mcpserver/mcpserver.py` (`mcp` instance, `main()`).
  - Tools are grouped in `querydocs_tools.py`, `standalone_tools.py`, `restapi_tools.py` (and `safekit_jira` when installed).

## Testing

Tests live in the workspace's `tests/` directory: `safekit_mcpserver/tests/`.

Run them from the `safekit_mcpserver/` directory:

```powershell
cd safekit_mcpserver
uv run pytest                                   # all tests
uv run pytest tests/test_mcpserver_list.py      # single file
uv run pytest -k "nfsbox"                       # by keyword
```

The [`rt` skill](.github/skills/rt/SKILL.md) wraps these commands and reports the results.

Notes:

- `asyncio_mode = "auto"`: write async tests as plain `async def test_...` without `@pytest.mark.asyncio`.
- Test MCP tools in-memory through the FastMCP client instead of starting a server:

  ```python
  from fastmcp.client import Client
  from safekit_mcpserver.mcpserver import mcp

  @pytest.fixture
  async def main_mcp_client():
      async with Client(transport=mcp) as client:
          yield client
  ```

- `conftest.py` runs the session in a temporary working directory, so don't rely on the CWD for file paths.
- An HTML report is written to `safekit_mcpserver/reports/report.html` and opened automatically at the end of the run.
- Name new test files `tests/test_<tool_name>.py`, one file per MCP tool.
- Some tests hit a live SafeKit instance (`SAFEKIT_URL`, default `http://localhost:9010`; `SAFEKIT_APIKEY`). If no instance is reachable, report those failures as environment-related, not code regressions.

## Conventions

- Start each source file with the header `# Copyright 2026 Eviden`.
- In code that runs inside the MCP server (tools, server setup), log to `stderr` through `logging`. Never `print` to stdout there, because it breaks the stdio transport.
- Never commit secrets, API keys or tokens.
