# mcp-sqlite-readonly

Read-only SQLite MCP server with query timeouts, row caps, parameterized queries, and write-statement blocking.
Built with Python for agentic AI systems and MCP servers, it is designed to run locally and be exercised entirely offline in tests.

## Problem

Agents need database answers without write access. This server opens SQLite read-only, rejects writes and multi-statements, caps rows, and enforces a wall-clock progress deadline.

## Quickstart

1. Install:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

2. Query once:

```bash
mcp-sqlite-readonly query 'select * from items limit 5' --database app.db --limit 5
```

3. Serve tools:

```bash
mcp-sqlite-readonly serve --database app.db --max-rows 100 --timeout 2
```

## Architecture

Connections use a `mode=ro` URI. Validation allows only SELECT/WITH, one statement, and no administrative keywords. A progress handler aborts queries past the deadline; results are fetched with one extra row to report truncation.

## Usage

```python
from mcp_sqlite_readonly import ReadonlySqlite

print(ReadonlySqlite("app.db").query("select * from items"))
```

CLI commands: `serve --database PATH [--timeout SECONDS] [--max-rows N]` and `query SQL --database PATH [--limit N] [--timeout SECONDS]`.

## License

Apache-2.0. See [LICENSE](LICENSE).
