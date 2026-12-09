# SafeKit MCP Server

MCP server allowing AI assistants (GitHub Copilot, Claude) to query SafeKit documentation and analyze snapshots.

## Project structure

| Directory                             | Description                                               |
| ------------------------------------- | --------------------------------------------------------- |
| `safekit_mcpserver/`                  | MCP server package (source, build, tests, workspaces)     |
| `safekit_mcpserver/safekit_embedding` | library abstracting embedding function(s), used by server |

## Prerequisites

- Python 3.14
- `uv` (see [safekit_mcpserver/build/INSTALL.md](safekit_mcpserver/build/INSTALL.md))

## Usage

1. Build, run and test the MCP server — see [safekit_mcpserver/README.md](safekit_mcpserver/README.md)
2. Deploy and connect your MCP host — see [safekit_mcpserver/build/INSTALL.md](safekit_mcpserver/build/INSTALL.md)
