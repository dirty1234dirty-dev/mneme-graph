"""MCP stdio server exposing the code graph and layered memory."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .config import VERSION, resolve_root
from .db import Database
from .graph import Indexer
from .memory import MemoryStore, format_memories

PROTOCOL_VERSION = "2025-06-18"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "mneme_pack",
        "description": (
            "Build a small, ranked context pack for a coding task. Returns only the code, "
            "signatures, graph links, and project memories needed to start work. Use this "
            "before grepping or reading whole files."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "task": {"type": "string", "description": "What you are trying to change or understand."},
                "budget": {"type": "integer", "minimum": 200, "maximum": 8000, "default": 1200},
                "include_memory": {"type": "boolean", "default": True},
            },
            "required": ["task"],
        },
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    },
    {
        "name": "mneme_search",
        "description": "Search indexed symbols by name, docstring, code, or path. Returns compact hits, not full files.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 10},
            },
            "required": ["query"],
        },
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    },
    {
        "name": "mneme_impact",
        "description": "Show callers, callees, and affected files for a symbol. Use before refactors and API changes.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "Symbol name or qualified name."},
                "depth": {"type": "integer", "minimum": 1, "maximum": 4, "default": 2},
            },
            "required": ["symbol"],
        },
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    },
    {
        "name": "mneme_remember",
        "description": (
            "Persist a durable project fact, decision, pattern, or SOP in layered memory. "
            "Duplicates are merged by content hash; decisions can supersede older memories."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "body": {"type": "string"},
                "kind": {"type": "string", "enum": ["episode", "fact", "decision", "pattern", "sop", "skill"], "default": "fact"},
                "layer": {"type": "string", "enum": ["L0", "L1", "L2", "L3"]},
                "tags": {"type": "array", "items": {"type": "string"}},
                "confidence": {"type": "number", "minimum": 0, "maximum": 1, "default": 0.8},
                "source": {"type": "string", "default": "agent"},
                "supersedes": {"type": "string"},
            },
            "required": ["title", "body"],
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True},
    },
    {
        "name": "mneme_recall",
        "description": "Recall the most relevant layered memories for a query, ordered by layer, relevance, confidence, recency, and use.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 30, "default": 8},
                "layer": {"type": "string", "enum": ["L0", "L1", "L2", "L3"]},
            },
            "required": ["query"],
        },
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    },
    {
        "name": "mneme_status",
        "description": "Show index size, languages, last sync, memory counts, and whether FTS/auto-sync are active.",
        "inputSchema": {"type": "object", "properties": {}},
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    },
    {
        "name": "mneme_index",
        "description": "Build or incrementally sync the local code graph. Normally unnecessary because tools auto-sync.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "force": {"type": "boolean", "default": False},
            },
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True},
    },
    {
        "name": "mneme_consolidate",
        "description": "Merge duplicate memories and archive stale, unused low-confidence L1 facts. No hard deletes.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "older_than_days": {"type": "integer", "minimum": 0, "maximum": 3650, "default": 180},
            },
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True},
    },
    {
        "name": "mneme_forget",
        "description": "Archive a memory by id. The record is retained and can be inspected in exports.",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "string"}},
            "required": ["id"],
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True},
    },
]


class Runtime:
    def __init__(self, root: Path, auto_sync: bool = True):
        self.root = root
        self.db = Database(root=root)
        self.db.open()
        self.indexer = Indexer(root, db=self.db, auto_sync=auto_sync)
        self.memory = MemoryStore(self.db, root)

    def call(self, name: str, args: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        if name == "mneme_pack":
            result = self.indexer.pack(
                str(args.get("task", "")),
                budget=int(args.get("budget", 1200)),
                include_memory=bool(args.get("include_memory", True)),
            )
            return result.text, result.as_dict()
        if name == "mneme_search":
            hits = self.indexer.search(str(args.get("query", "")), int(args.get("limit", 10)))
            lines = [f"# Search: {args.get('query', '')}"]
            for hit in hits:
                lines.append(
                    f"- `{hit.get('file_path')}:{hit.get('start_line')}` — "
                    f"{hit.get('qualname')} ({hit.get('kind')}, score {hit.get('score')})"
                )
                if hit.get("snippet"):
                    lines.append(f"  {hit['snippet'][:180]}")
            if len(lines) == 1:
                lines.append("No symbols matched. Try a more concrete name.")
            return "\n".join(lines), {"hits": hits}
        if name == "mneme_impact":
            result = self.indexer.impact(str(args.get("symbol", "")), int(args.get("depth", 2)))
            if not result:
                return f"Symbol not found: {args.get('symbol', '')}", {"found": False}
            lines = [
                f"# Impact: {result['root']['qualname']} ({result['root']['path']}:{result['root']['line']})",
                f"Affected files: {len(result['affected_files'])}",
            ]
            for path in result["affected_files"]:
                lines.append(f"- {path}")
            if result["callers"]:
                lines.append("## Callers")
                for item in result["callers"]:
                    lines.append(f"- {item['qualname']} (`{item['path']}:{item['line']}`, depth {item['depth']})")
            if result["callees"]:
                lines.append("## Callees")
                for item in result["callees"]:
                    location = f"`{item['path']}:{item['line']}`" if item.get("path") else "external"
                    lines.append(f"- {item['qualname']} ({location}, depth {item['depth']})")
            return "\n".join(lines), result
        if name == "mneme_remember":
            memory, created = self.memory.remember(
                title=str(args.get("title", "")),
                body=str(args.get("body", "")),
                kind=str(args.get("kind", "fact")),
                layer=args.get("layer"),
                tags=args.get("tags"),
                confidence=float(args.get("confidence", 0.8)),
                source=str(args.get("source", "agent")),
                supersedes=str(args.get("supersedes", "")),
            )
            action = "created" if created else "merged duplicate"
            return f"{action}: {memory.id} ({memory.layer}/{memory.kind}) {memory.title}", memory.as_dict()
        if name == "mneme_recall":
            memories = self.memory.recall(
                str(args.get("query", "")),
                limit=int(args.get("limit", 8)),
                layer=args.get("layer"),
            )
            text = format_memories(memories, budget=1600) or "No memories matched."
            return text, {"memories": memories}
        if name == "mneme_status":
            status = self.indexer.status()
            status["memory"] = self.memory.stats()
            return json.dumps(status, indent=2, ensure_ascii=False), status
        if name == "mneme_index":
            result = self.indexer.sync(force=bool(args.get("force", False)))
            return json.dumps(result, indent=2, ensure_ascii=False), result
        if name == "mneme_consolidate":
            result = self.memory.consolidate(int(args.get("older_than_days", 180)))
            return json.dumps(result, indent=2, ensure_ascii=False), result
        if name == "mneme_forget":
            ok = self.memory.forget(str(args.get("id", "")))
            return ("archived" if ok else "memory not found"), {"archived": ok}
        raise ValueError(f"unknown tool: {name}")


def _response(request_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _error(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def serve(runtime: Runtime, stdin=None, stdout=None) -> None:
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError as exc:
            _write(stdout, _error(None, -32700, f"parse error: {exc}"))
            continue
        request_id = request.get("id")
        method = request.get("method", "")
        params = request.get("params") or {}
        if method == "initialize":
            requested = str(params.get("protocolVersion", ""))
            version = requested if requested in {"2024-11-05", "2025-03-26", "2025-06-18"} else PROTOCOL_VERSION
            _write(
                stdout,
                _response(
                    request_id,
                    {
                        "protocolVersion": version,
                        "capabilities": {"tools": {"listChanged": False}},
                        "serverInfo": {"name": "mneme-graph", "version": VERSION},
                        "instructions": (
                            "Call mneme_pack first for repository tasks. Use mneme_impact before "
                            "refactors, and mneme_remember for durable decisions and project facts."
                        ),
                    },
                ),
            )
        elif method in {"notifications/initialized", "initialized"}:
            continue
        elif method == "tools/list":
            _write(stdout, _response(request_id, {"tools": TOOLS}))
        elif method == "tools/call":
            name = params.get("name", "")
            args = params.get("arguments") or {}
            try:
                text, structured = runtime.call(name, args)
                _write(
                    stdout,
                    _response(
                        request_id,
                        {
                            "content": [{"type": "text", "text": text}],
                            "structuredContent": structured,
                            "isError": False,
                        },
                    ),
                )
            except Exception as exc:
                _write(
                    stdout,
                    _response(
                        request_id,
                        {
                            "content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}],
                            "isError": True,
                        },
                    ),
                )
        elif method == "ping":
            _write(stdout, _response(request_id, {}))
        elif method == "resources/list":
            _write(stdout, _response(request_id, {"resources": []}))
        elif method == "prompts/list":
            _write(stdout, _response(request_id, {"prompts": []}))
        elif request_id is not None:
            _write(stdout, _error(request_id, -32601, f"method not found: {method}"))
    runtime.db.close()


def _write(stdout, payload: dict[str, Any]) -> None:
    stdout.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n")
    stdout.flush()


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    parser = argparse.ArgumentParser(description="MnemeGraph MCP stdio server")
    parser.add_argument("--root", help="Repository root (default: MNEME_ROOT or cwd)")
    parser.add_argument("--no-auto-sync", action="store_true")
    parser.add_argument("--version", action="version", version=VERSION)
    args = parser.parse_args(argv)
    root = resolve_root(args.root)
    runtime = Runtime(root, auto_sync=not args.no_auto_sync)
    try:
        serve(runtime)
    except KeyboardInterrupt:
        runtime.db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
