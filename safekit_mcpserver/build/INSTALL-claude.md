# Claude Desktop — Host Configuration

Download Claude Desktop: [Windows x64](https://claude.ai/api/desktop/win32/x64/setup/latest/redirect)

## Stdio transport

The host starts and stops the MCP server automatically. No separate process to manage.

Open the configuration file through Claude Desktop:

1. Open Claude Desktop settings.
2. Select **Desktop app**, then **Manage** next to **Extensions**.
3. Under **Local MCP servers**, click the button to edit the configuration.
4. If a folder opens, open `claude_desktop_config.json` in a text editor. If the file opens directly, edit it there.
5. Add the configuration below, preserving any existing entries, and save the file.

The file location depends on the installation:

- In Windows, possible locations include:
  - `%APPDATA%\Claude\claude_desktop_config.json`
  - `%LOCALAPPDATA%\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming\Claude\claude_desktop_config.json`
  - `%LOCALAPPDATA%\Claude-Data\claude_pzs8sxrjxfjjc\claude_desktop_config.json`
- In Linux: `~/.config/claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "safekit-mcpserver": {
      "command": "safekit-mcpserver",
      "args": ["--stdio"]
    }
  }
}
```

**Note**: If `safekit-mcpserver` is not found, use the full path:

- Windows: `C:\Users\<user>\.local\bin\safekit-mcpserver.exe`
- Linux: `/home/<user>/.local/bin/safekit-mcpserver`

**Note**: After modifying `claude_desktop_config.json`, Claude Desktop may not pick up the changes immediately. Kill all remaining Claude processes (Task Manager on Windows, `pkill claude` on Linux), then relaunch Claude Desktop.

---

## HTTP transport

See [INSTALL.md](INSTALL.md) for how to start the SafeKit MCP server.

### Host configuration

```json
{
  "mcpServers": {
    "safekit-mcpserver": {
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

For stdio transport, add an `"env"` block to the server configuration:

```json
{
  "mcpServers": {
    "safekit-mcpserver": {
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

Copy `AGENTS.md` at the root of your workspace. Claude Desktop/Code loads this file automatically and applies it as custom instructions to every conversation.
