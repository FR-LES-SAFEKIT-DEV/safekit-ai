# GitHub Copilot Desktop — Host Configuration

Download and install: [GitHub Copilot Desktop](https://github.com/github/app)

## Stdio transport

The host starts and stops the MCP server automatically. No separate process to manage.
_At the time of this writing, stdio handshake may fail. If it does, use HTTP transport._

1. Start GitHub Copilot Desktop, click on **Customize** (lower left icon).
2. Click on **Add** and select **MCP Servers**.
3. Add a custom server

- Server type: `Local`
- Command: `safekit-mcpserver`
  **Note**: If `safekit-mcpserver` is not found, use the full path:
  - Windows: `C:\Users\<user>\.local\bin\safekit-mcpserver.exe`
  - Linux: `/home/<user>/.local/bin/safekit-mcpserver`

- Argument: `--stdio`

The configuration file is located at `~/.copilot/mcp-config.json`:

```json
{
  "mcpServers": {
    "safekit-mcpserver": {
      "tools": ["*"],
      "type": "local",
      "command": "safekit-mcpserver",
      "args": ["--stdio"]
    }
  }
}
```

---

## HTTP transport

See [INSTALL.md](INSTALL.md) for how to start the SafeKit MCP server.

### Host configuration

```json
{
  "mcpServers": {
    "safekit-mcpserver": {
      "tools": ["*"],
      "type": "http",
      "url": "http://localhost:8000/mcp"
    }
  }
}
```

**Note**: Replace the URL with the actual server address if not running on localhost. Use `https://` if the server is configured with SSL.

---

## Additional tools (stdio transport)

Some tools require environment variables to connect to external services (SafeKit node, Jira). See [INSTALL.md](INSTALL.md) for the full list.

For stdio transport, add `"env"` to the server configuration:

```json
{
  "mcpServers": {
    "safekit-mcpserver": {
      "tools": ["*"],
      "type": "local",
      "command": "safekit-mcpserver",
      "args": ["--stdio"],
      "env": {
        "SAFEKIT_URL": "https://safekit-server:9453",
        "SAFEKIT_APIKEY": "your-api-key",
        "JIRA_BASE_URL": "https://your-company.atlassian.net",
        "JIRA_EMAIL": "your-email@example.com",
        "JIRA_API_TOKEN": "your-api-token"
      }
    }
  }
}
```

Only include the variables you need. For HTTP transport, set them before starting the SafeKit MCP server (see [INSTALL.md](INSTALL.md)).

---

## AGENTS.md (optional)

The file [AGENTS.md](AGENTS.md) contains instructions that configure the AI assistant as **SafeKit Agent** — with SafeKit-specific terminology, answering conventions, and a mandatory disclaimer.

Copy `AGENTS.md` at the root of your workspace. Copilot Desktop loads this file automatically and applies it as custom instructions to every conversation.
