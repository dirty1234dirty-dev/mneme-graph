"""Command line interface for MnemeGraph."""

from __future__ import annotations

import argparse
import contextlib
import json
import sys
from pathlib import Path
from typing import Any, Iterator

from . import installer
from .config import VERSION, resolve_root
from .db import Database
from .graph import Indexer
from .memory import MemoryStore, format_memories


@contextlib.contextmanager
def open_indexer(root: Path, auto_sync: bool = True) -> Iterator[tuple[Indexer, MemoryStore]]:
    db = Database(root=root)
    db.open()
    try:
        indexer = Indexer(root, db=db, auto_sync=auto_sync)
        yield indexer, MemoryStore(db, root)
    finally:
        db.close()


def _print_json(data: Any) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mneme",
        description="Local code graph + layered memory for coding agents.",
    )
    parser.add_argument("--root", help="Repository root (default: MNEME_ROOT or cwd)")
    parser.add_argument("--version", action="version", version=VERSION)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("index", help="Build or incrementally sync the index")
    p.add_argument("--force", action="store_true", help="Re-parse every file")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("sync", help="Alias for incremental index")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("pack", help="Build a token-budgeted context pack")
    p.add_argument("task", nargs="+", help="Task or question")
    p.add_argument("--budget", type=int, default=1200)
    p.add_argument("--no-memory", action="store_true")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("search", help="Search symbols")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("impact", help="Callers, callees, and affected files")
    p.add_argument("symbol")
    p.add_argument("--depth", type=int, default=2)
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("remember", help="Persist a project memory")
    p.add_argument("--title", required=True)
    p.add_argument("--body", required=True)
    p.add_argument("--kind", default="fact", choices=["episode", "fact", "decision", "pattern", "sop", "skill"])
    p.add_argument("--layer", choices=["L0", "L1", "L2", "L3"])
    p.add_argument("--tags", default="")
    p.add_argument("--confidence", type=float, default=0.8)
    p.add_argument("--source", default="cli")
    p.add_argument("--supersedes", default="")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("recall", help="Recall layered memories")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=8)
    p.add_argument("--layer", choices=["L0", "L1", "L2", "L3"])
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("status", help="Index and memory status")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("consolidate", help="Merge duplicate memories and archive stale facts")
    p.add_argument("--older-than-days", type=int, default=180)
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("forget", help="Archive a memory by id")
    p.add_argument("id")

    p = sub.add_parser("export", help="Export memories as JSON")
    p.add_argument("--output", help="Write to a file instead of stdout")

    p = sub.add_parser("install", help="Wire the MCP server into an agent")
    p.add_argument("--target", required=True, choices=["qoder", "claude", "cursor", "gemini", "vscode", "opencode", "codex", "all"])
    p.add_argument("--scope", choices=["user", "project"], default="user")
    p.add_argument("--path", help="Custom config path")
    p.add_argument("--server-root", help="Pin the MCP server to one repository")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("uninstall", help="Remove only the MnemeGraph MCP entry")
    p.add_argument("--target", required=True, choices=["qoder", "claude", "cursor", "gemini", "vscode", "opencode", "codex", "all"])
    p.add_argument("--scope", choices=["user", "project"], default="user")
    p.add_argument("--path", help="Custom config path")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("mcp", help="Run the MCP stdio server")
    p.add_argument("--no-auto-sync", action="store_true")

    p = sub.add_parser("doctor", help="Show paths, index status, and client wiring")
    p.add_argument("--scope", choices=["user", "project"], default="user")
    p.add_argument("--json", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    args = build_parser().parse_args(argv)
    root = resolve_root(args.root)

    if args.command in {"index", "sync"}:
        with open_indexer(root) as (indexer, _):
            result = indexer.sync(force=bool(getattr(args, "force", False)))
        if args.json:
            _print_json(result)
        else:
            counts = result["counts"]
            print(
                f"Indexed {result['indexed']} file(s), {result['unchanged']} unchanged, "
                f"removed {result['removed']} in {result['seconds']}s"
            )
            print(f"Files {counts['files']} | symbols {counts['symbols']} | edges {counts['edges']}")
            for error in result["errors"]:
                print(f"[warn] {error}", file=sys.stderr)
        return 0

    if args.command == "pack":
        task = " ".join(args.task)
        with open_indexer(root) as (indexer, _):
            result = indexer.pack(task, budget=args.budget, include_memory=not args.no_memory)
        if args.json:
            _print_json(result.as_dict())
        else:
            print(result.text)
        return 0

    if args.command == "search":
        with open_indexer(root) as (indexer, _):
            hits = indexer.search(args.query, limit=args.limit)
        if args.json:
            _print_json(hits)
        else:
            for hit in hits:
                print(f"{hit['file_path']}:{hit['start_line']}  {hit['qualname']} ({hit['kind']}, {hit['score']})")
        return 0

    if args.command == "impact":
        with open_indexer(root) as (indexer, _):
            result = indexer.impact(args.symbol, depth=args.depth)
        if not result:
            print(f"Symbol not found: {args.symbol}", file=sys.stderr)
            return 2
        if args.json:
            _print_json(result)
        else:
            print(f"Impact: {result['root']['qualname']} ({result['root']['path']}:{result['root']['line']})")
            print(f"Affected files: {len(result['affected_files'])}")
            for path in result["affected_files"]:
                print(f"- {path}")
            for label, key in (("Callers", "callers"), ("Callees", "callees")):
                if result[key]:
                    print(f"{label}:")
                    for item in result[key]:
                        print(f"- {item['qualname']} ({item['path']}:{item['line']}) depth {item['depth']}")
        return 0

    if args.command == "remember":
        with open_indexer(root) as (_, memory):
            record, created = memory.remember(
                title=args.title,
                body=args.body,
                kind=args.kind,
                layer=args.layer,
                tags=args.tags,
                confidence=args.confidence,
                source=args.source,
                supersedes=args.supersedes,
            )
        if args.json:
            _print_json(record.as_dict())
        else:
            print(("created " if created else "merged duplicate ") + f"{record.id} ({record.layer}/{record.kind})")
        return 0

    if args.command == "recall":
        with open_indexer(root) as (_, memory):
            memories = memory.recall(args.query, limit=args.limit, layer=args.layer)
        if args.json:
            _print_json(memories)
        else:
            print(format_memories(memories, budget=1600) or "No memories matched.")
        return 0

    if args.command == "status":
        with open_indexer(root) as (indexer, memory):
            status = indexer.status()
            status["memory"] = memory.stats()
        if args.json:
            _print_json(status)
        else:
            print(json.dumps(status, indent=2, ensure_ascii=False))
        return 0

    if args.command == "consolidate":
        with open_indexer(root) as (_, memory):
            result = memory.consolidate(older_than_days=args.older_than_days)
        _print_json(result) if args.json else print(
            f"merged {result['merged']}, archived stale {result['archived_stale']}, "
            f"active {result['active_after']}"
        )
        return 0

    if args.command == "forget":
        with open_indexer(root) as (_, memory):
            ok = memory.forget(args.id)
        print("archived" if ok else "memory not found")
        return 0 if ok else 2

    if args.command == "export":
        with open_indexer(root) as (_, memory):
            payload = memory.export()
        text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
        if args.output:
            Path(args.output).write_text(text, encoding="utf-8")
            print(f"wrote {len(payload)} memories to {args.output}")
        else:
            print(text, end="")
        return 0

    if args.command == "install":
        result = installer.install(
            args.target,
            scope=args.scope,
            path=args.path,
            root=args.server_root,
            dry_run=args.dry_run,
        )
        _print_json(result) if args.json else _print_install(result)
        return 0

    if args.command == "uninstall":
        result = installer.uninstall(
            args.target,
            scope=args.scope,
            path=args.path,
            dry_run=args.dry_run,
        )
        _print_json(result) if args.json else _print_install(result)
        return 0

    if args.command == "mcp":
        from .mcp_server import Runtime, serve

        runtime = Runtime(root, auto_sync=not args.no_auto_sync)
        serve(runtime)
        return 0

    if args.command == "doctor":
        with open_indexer(root) as (indexer, memory):
            status = indexer.status()
            status["memory"] = memory.stats()
        status["clients"] = installer.status(scope=args.scope)
        status["package"] = str(Path(__file__).resolve().parents[1])
        _print_json(status) if args.json else print(json.dumps(status, indent=2, ensure_ascii=False))
        return 0

    return 1


def _print_install(result: dict[str, Any]) -> None:
    if "results" in result:
        for item in result["results"]:
            if "error" in item:
                print(f"{item.get('target')}: error: {item['error']}")
            else:
                action = item.get("action", "?")
                print(f"{item.get('target')}: {action} -> {item.get('path')}")
        return
    action = result.get("action", "?")
    print(f"{result.get('target')}: {action} -> {result.get('path')}")
    if result.get("backup"):
        print(f"backup: {result['backup']}")
    if result.get("dry_run"):
        print("dry-run: no file written")


if __name__ == "__main__":
    raise SystemExit(main())
