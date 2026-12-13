"""CLI for mcp-sqlite-readonly."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .core import ReadonlySqlite, SqliteMcpServer


def build_parser():
    p = argparse.ArgumentParser(
        prog="mcp-sqlite-readonly", description="Read-only SQLite MCP server."
    )
    sub = p.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help="serve JSON-RPC on stdio")
    serve.add_argument("--database", type=Path, required=True)
    serve.add_argument("--timeout", type=float, default=2.0)
    serve.add_argument("--max-rows", type=int, default=100)
    q = sub.add_parser("query", help="run one read-only query and print JSON")
    q.add_argument("sql")
    q.add_argument("--database", type=Path, required=True)
    q.add_argument("--limit", type=int, default=100)
    q.add_argument("--timeout", type=float, default=2.0)
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        db = ReadonlySqlite(
            args.database, timeout_seconds=args.timeout, max_rows=getattr(args, "max_rows", 100)
        )
        if args.command == "query":
            print(json.dumps(db.query(args.sql, limit=args.limit), indent=2, default=str))
            return 0
        SqliteMcpServer(db).serve_stdio(sys.stdin, sys.stdout)
        return 0
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
