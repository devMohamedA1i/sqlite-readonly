"""Read-only SQLite MCP server with timeouts and row caps."""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path


class QueryBlockedError(ValueError):
    pass


def validate_query(sql):
    text = str(sql).strip()
    if not text:
        raise QueryBlockedError("query is empty")
    lowered = text.lower()
    if not (lowered.startswith("select") or lowered.startswith("with")):
        raise QueryBlockedError("only SELECT and WITH queries are allowed")
    body = text.rstrip().rstrip(";")
    if ";" in body:
        raise QueryBlockedError("multiple statements are not allowed")
    banned = ("insert ", "update ", "delete ", "drop ", "alter ", "create ", "attach ", "pragma ")
    if any(token in lowered for token in banned):
        raise QueryBlockedError("write or administrative statements are not allowed")
    return text


class ReadonlySqlite:
    def __init__(self, database, timeout_seconds=2.0, max_rows=100):
        self.database = Path(database)
        self.timeout_seconds = float(timeout_seconds)
        self.max_rows = int(max_rows)

    def query(self, sql, limit=None, parameters=()):
        validated = validate_query(sql)
        cap = self.max_rows if limit is None else max(0, min(int(limit), self.max_rows))
        uri = f"file:{self.database}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=self.timeout_seconds)
        try:
            conn.row_factory = sqlite3.Row
            deadline = time.time() + self.timeout_seconds

            def progress():
                return 1 if time.time() > deadline else 0

            conn.set_progress_handler(progress, 1000)
            rows = conn.execute(validated, tuple(parameters)).fetchmany(cap + 1)
            truncated = len(rows) > cap
            return {"rows": [dict(r) for r in rows[:cap]], "truncated": truncated, "row_cap": cap}
        finally:
            conn.close()


class SqliteMcpServer:
    def __init__(self, db):
        self.db = db

    def handle(self, message):
        method = message.get("method")
        msg_id = message.get("id")
        params = message.get("params") or {}
        if str(method).startswith("notifications/"):
            return None
        try:
            if method == "initialize":
                result = {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "mcp-sqlite-readonly", "version": "0.1.0"},
                }
            elif method == "tools/list":
                result = {
                    "tools": [
                        {
                            "name": "sqlite_query",
                            "description": "Run a read-only SELECT with row cap",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "sql": {"type": "string"},
                                    "limit": {"type": "integer"},
                                },
                                "required": ["sql"],
                            },
                        }
                    ]
                }
            elif method == "tools/call":
                args = params.get("arguments") or {}
                if params.get("name") != "sqlite_query":
                    raise QueryBlockedError(f"unknown tool: {params.get('name')}")
                value = self.db.query(args.get("sql", ""), limit=args.get("limit"))
                result = {
                    "content": [{"type": "text", "text": json.dumps(value, default=str)}],
                    "isError": False,
                }
            elif method == "ping":
                result = {}
            else:
                return {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "error": {"code": -32601, "message": f"Method not found: {method}"},
                }
        except QueryBlockedError as exc:
            return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32602, "message": str(exc)}}
        except Exception as exc:
            return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32603, "message": str(exc)}}
        if msg_id is None:
            return None
        return {"jsonrpc": "2.0", "id": msg_id, "result": result}

    def serve_stdio(self, stdin, stdout):
        for line in stdin:
            if not line.strip():
                continue
            try:
                response = self.handle(json.loads(line))
            except json.JSONDecodeError:
                response = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": "Parse error"},
                }
            if response is not None:
                stdout.write(json.dumps(response) + "\n")
                stdout.flush()
