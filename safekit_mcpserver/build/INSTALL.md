# SafeKit MCP Server

MCP server allowing AI assistants to query SafeKit documentation and analyze snapshots.

Additional tools are available to interact with SafeKit nodes or Jira (see [Settings](#safekit-mcp-server-settings)).

The server supports two transports:

- **stdio** (recommended) — the MCP host starts and stops the server automatically. No separate process to manage.
- **HTTP** — the user starts the server manually as a standalone process. Multiple hosts can connect simultaneously.

Supported hosts: VS Code, Claude Desktop, GitHub Copilot Desktop (see [Host configuration](#host-configuration)).

> **Security and data protection** — You are solely responsible for installing and securing the server (network exposure, TLS, credentials) and for the data it processes. SafeKit snapshots, logs and traces may contain sensitive or personal data (host names, IP addresses, user names, application data): anonymize them before analysis and avoid sending confidential data to third-party AI services.

## Prerequisites

- `uv` — install with:

  Linux:

  ```bash
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ```

  Windows (PowerShell):

  ```powershell
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  ```

  Or, if Python is already installed:

  ```
  pip install uv
  ```

  Note: Python 3.14 is required but `uv` will download and manage it automatically if not already present.

## Download

Download on the host machine the `safekit-mcpserver.zip` that includes:

- `safekit_mcpserver-<server-version>-py3-none-any.whl`
- `safekit_embedding-<embedding-version>-py3-none-any.whl`
- `INSTALL.md` and the host-specific installation guides
- `AGENTS.md` (optional SafeKit Agent instructions)
- `LICENSE` and `NOTICE`

Replace the version placeholders in the commands below with the versions in
the wheel filenames included in the ZIP. The two package versions may differ.

## Installation

From the directory containing the `.whl` files:

```
uv tool install --python 3.14 ./safekit_mcpserver-<server-version>-py3-none-any.whl --with ./safekit_embedding-<embedding-version>-py3-none-any.whl
```

Jira tools are not included in this archive, and this build does not produce a
`safekit_jira` wheel. If you have been provided with a compatible Jira wheel
separately, add it with `--with ./safekit_jira-<version>.whl` and configure
`JIRA_BASE_URL`, `JIRA_EMAIL`, and `JIRA_API_TOKEN`. Jira tools remain disabled
unless the package is installed and all three credentials are configured.

This installs the `safekit-mcpserver` command globally in `~/.local/bin/` (Linux) or `%USERPROFILE%\.local\bin\` (Windows).

**Note**:
To ensure the `safekit-mcpserver` command is available in your shell, either add the MCP server install directory to your `PATH` environment variable, or run:

```
uv tool update-shell
```

## Update

```
uv tool install --force --python 3.14 ./safekit_mcpserver-<server-version>-py3-none-any.whl --with ./safekit_embedding-<embedding-version>-py3-none-any.whl
```

## Uninstall

```
uv tool uninstall safekit-mcpserver
```

## Free disk space

`uv` maintains a local cache that can grow large over time. This cache is only used during installation and is not needed at runtime. You can safely clean it at any time:

```
uv cache clean
```

---

## Starting the server

- **stdio transport**

  The MCP host starts the server automatically with:

  ```
  safekit-mcpserver --stdio
  ```

  The user has nothing to do.

- **HTTP transport**

  The user must start the server manually with:

  ```
  safekit-mcpserver
  ```

  The server listens on `http://localhost:8000/mcp` by default. See the settings section below to change the port or enable HTTPS.

---

## Host configuration

See the configuration guide for your MCP host:

- [INSTALL-vscode.md](INSTALL-vscode.md) — VS Code (GitHub Copilot)
- [INSTALL-claude.md](INSTALL-claude.md) — Claude Desktop
- [INSTALL-copilot-desktop.md](INSTALL-copilot-desktop.md) — GitHub Copilot Desktop

---

## SafeKit MCP server settings

Transport and integration settings are configured via environment variables.

### Replace the documentation database

Use `--chromadb-path` to select the database directory. Add
`--import-chromadb <local-zip-or-http-url>` to replace it at startup; remove the
option afterward if replacement should not recur on every startup. The ZIP must
contain one top-level directory with `chroma.sqlite3` and the remaining Chroma
files. Stop other processes using the database first and ensure the database
directory and its parent are writable.

To allow connected clients to replace it while the server is running, start
with `--enable-database-import-tool` and call `replace_safekit_database` with
the ZIP path or URL in `source`. This destructive tool is disabled by default:
only enable it for trusted clients, as they can read server-local files and
access URLs from the server.

The server preserves the current long-term memory collection, merging it with
any archived memory and preferring current records for duplicate IDs. Other
collections are replaced. Invalid archives or incompatible memory collections
abort the import. Activation failures trigger rollback; a failed rollback
reports the retained recovery directory. No fixed archive-size limits apply.

### Environment settings

- **stdio transport**

  See the host-specific guides above for how to pass these variables.

- **HTTP transport**

  These environment variables must be set before starting the server, for example:
  - Windows:

    `$env:SAFEKIT_MCP_PORT = "9090"`

  - Linux:

    `export SAFEKIT_MCP_PORT=9090`

### HTTP transport (optional)

| Variable           | Description                                                                |
| ------------------ | -------------------------------------------------------------------------- |
| `SAFEKIT_MCP_PORT` | Listening port, e.g. `9090` (default `8000`)                               |
| `SSL_CERTFILE`     | Path to the TLS certificate file, e.g. `/path/to/cert.pem` (enables HTTPS) |
| `SSL_KEYFILE`      | Path to the TLS private key file, e.g. `/path/to/key.pem` (enables HTTPS)  |

### Additional tools: SafeKit node connection (optional)

These variables enable tools to interact with a SafeKit node (module control, log retrieval, state monitoring, etc.):

| Variable         | Description                                                                                                                                                                                                          |
| ---------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `SAFEKIT_URL`    | Base URL of the SafeKit web console, e.g. `http://safekit-server:9010` or `https://safekit-server:9453`                                                                                                              |
| `SAFEKIT_APIKEY` | API key for authentication (generate with procedure described in [section 10.9.5.2](https://safekit.eviden.com/products/high-availability-software-for-application-clustering/safekit-user-guide-82/#_Toc231370125)) |

### Additional tools: Jira integration (optional)

These variables enable tools to search Jira issues:

| Variable         | Description                                                                                                         |
| ---------------- | ------------------------------------------------------------------------------------------------------------------- |
| `JIRA_BASE_URL`  | Base URL of the Jira instance, e.g. `https://your-company.atlassian.net`                                                 |
| `JIRA_EMAIL`     | Email used for Jira API authentication, e.g. `user@example.com`                                                     |
| `JIRA_API_TOKEN` | API token (generate from [Atlassian account settings](https://id.atlassian.com/manage-profile/security/api-tokens)) |
