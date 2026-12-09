# safekit_mcpserver

MCP server for SafeKit, using the streamable-http transport listening on port 8000 or stdio transport.

For deployment and host configuration, see [build/INSTALL.md](build/INSTALL.md).

## Development

Requirements:

- `uv` must be installed and available on `PATH` (see [build/INSTALL.md](build/INSTALL.md))
- Python 3.14

### Update the vector store

1. **Generate the documentation database from md files (in ./md directory)** — see [safekit_vectorstore/README.md](safekit_vectorstore/README.md)

   ```
   cd /ai_mcp/safekit_mcpserver/safekit_vectorstore/
   uv run safekit-vectorstore --adduri ./md
   ```

   - md built in safekit_vectorstore/md
   - database built in safekit_vectorstore/chroma_db

2. **Copy the generated `chroma_db/`** directory into `src/safekit_mcpserver/`:

   ```
   cd /ai_mcp/safekit_mcpserver
   rm -rf ./src/safekit_mcpserver/chroma_db
   cp -r ./safekit_vectorstore/chroma_db ./src/safekit_mcpserver/
   ```

### Build

Run from the `safekit_mcpserver/` directory:

```bash
uv build --all-packages
```

### Distribute

Run from the `safekit_mcpserver/` directory:

```bash
python make_build.py
```

This builds wheels, copies them into `build/`, and creates `safekit-mcpserver.zip` ready for distribution.

### Run locally

```bash
# HTTP mode (default)
uv run safekit-mcpserver

# stdio mode
uv run safekit-mcpserver --stdio

# With custom ChromaDB path
uv run safekit-mcpserver --chromadb-path /path/to/chroma_db
```

### Replace the Chroma database from a ZIP

The ZIP must contain a single top-level directory with `chroma.sqlite3` and the
rest of its Chroma files. Create it from a database that is not in use. The
server needs write access to the configured database directory and its parent.
Stop any other process using the database before replacing it.

To replace the configured database at startup, use a local path or HTTP(S) URL:

```powershell
uv run safekit-mcpserver --chromadb-path C:\data\chroma_db --import-chromadb C:\data\chroma_db.zip
uv run safekit-mcpserver --chromadb-path C:\data\chroma_db --import-chromadb https://example.com/chroma_db.zip
```

The import runs on **every startup** while `--import-chromadb` is present.
Omit `--chromadb-path` to use the bundled default. To enable live replacement,
start with `--enable-database-import-tool` and call the
`replace_safekit_database` MCP tool with a `source` local path or HTTP(S) URL.
The tool is disabled by default; enabling it gives connected clients access to
server-local files and URLs and permits destructive database replacement.
Enable it only for trusted clients.

Replacement preserves and merges the current `SKmcp_longterm_memory` collection;
current records take precedence for conflicting IDs. Other existing collections
are replaced. An invalid archive or incompatible memory collection aborts the
import. The server stages the new database and attempts rollback on activation
failure; if rollback fails, the error identifies the retained recovery directory.
There are no fixed archive-size limits, so ensure sufficient disk space.

### Tests

Tests can use mock or connect to a real SafeKit REST API.

Set `SAFEKIT_TEST_MOCK_RESPONSE=1` to use mock.

To use the real API, set:

```
SAFEKIT_URL="http://localhost:9010"
SAFEKIT_APIKEY="your api key"
```

Run the tests from the `safekit_mcpserver/` directory:

```bash
uv run pytest
```

To run a single test file:

```bash
uv run pytest tests/test_query_safekit_doc.py
```

---

## Reference

### safekit-mcpserver options

| Option                          | Description                                                                       |
| ------------------------------- | --------------------------------------------------------------------------------- |
| `--stdio`                       | Run in stdio transport mode instead of HTTP                                       |
| `--chromadb-path`               | Path to the ChromaDB database (default: bundled `chroma_db/` next to the package) |
| `--import-chromadb`             | Replace the configured database from a local ZIP or HTTP(S) URL on each startup   |
| `--enable-database-import-tool` | Enable the destructive `replace_safekit_database` MCP tool                        |
| `--clean-query`                 | Enable query preprocessing (lowercase, stopword removal, lemmatization)           |
| `--version`                     | Show version and exit                                                             |

### Environment variables

| Variable           | Default                 | Description                             |
| ------------------ | ----------------------- | --------------------------------------- |
| `SAFEKIT_URL`      | `http://localhost:9010` | SafeKit REST API base URL               |
| `SAFEKIT_APIKEY`   | _(disabled)_            | API key for SafeKit REST API tools      |
| `SAFEKIT_MCP_PORT` | `8000`                  | HTTP listening port                     |
| `SSL_CERTFILE`     |                         | Path to TLS certificate (PEM) for HTTPS |
| `SSL_KEYFILE`      |                         | Path to TLS private key (PEM) for HTTPS |
| `JIRA_BASE_URL`    |                         | Jira instance URL (enables Jira tools)  |
| `JIRA_EMAIL`       |                         | Email for Jira authentication           |
| `JIRA_API_TOKEN`   |                         | Jira API token                          |

### safekit_vectorstore

See [safekit_vectorstore/README.md](safekit_vectorstore/README.md) for full details.

### safekit_embedding

Text preprocessing library (NLTK-based: lowercasing, stopword removal, lemmatization) used to clean text before generating embeddings. Ensures queries and documents are embedded consistently.

### Long-term memory tools

`remember_safekit_info` upserts supplied documents into the `SKmcp_longterm_memory` collection and returns one SHA-256 ID per document. Use those IDs with `forget_safekit_memory` to remove individual documents, or use `forget_safekit_memories` to delete the entire collection. The collection can be searched with `query_safekit_doc`.

## Security and data protection

This software is provided "as is", under the terms of the Apache License 2.0. The user is solely responsible for:

- installing and running the MCP server, and securing it (network exposure, TLS, access control, protection of the `SAFEKIT_APIKEY` and `JIRA_API_TOKEN` credentials);
- the data processed through the server, in particular SafeKit snapshots, logs and traces, which may contain sensitive or personal data (host names, IP addresses, user names, application data);
- compliance with applicable regulations (such as the GDPR) and with the terms of use of the AI assistant or language model that receives the tools' output.

We recommend anonymizing snapshots and logs (removing or masking host names, IP addresses, user names and customer data) before analyzing them, and avoiding sending confidential data to third-party AI services.

## Trademarks

SafeKit™ is an Eviden® product. Eviden is a registered trademark. All other trademarks are the property of their respective owners.

The Apache License 2.0 that covers this software grants no trademark rights: the names and logos "SafeKit" and "Eviden" are protected trademarks, and no right to use them is granted, other than to describe the origin of this software accurately.
