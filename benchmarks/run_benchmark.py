#!/usr/bin/env python3
"""Reproducible context-token benchmark for MnemeGraph.

Baselines are intentionally simple and transparent:
  * whole-repo: read every indexed source file
  * grep+read: grep for the task terms, then read every matching file in full
  * mneme-pack: one mneme_pack call with a fixed token budget

Tokens are estimated with the same rule used by MnemeGraph: ceil(chars / 4).
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CORPUS = ROOT / "mneme_graph"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mneme_graph.config import VERSION, estimate_tokens  # noqa: E402
from mneme_graph.db import Database  # noqa: E402
from mneme_graph.graph import Indexer  # noqa: E402
from mneme_graph.memory import MemoryStore  # noqa: E402

TASKS = [
    ("context pack", "context pack token budget memory"),
    ("index sync", "incremental sync changed files hash"),
    ("layered memory", "layered memory dedupe consolidate layer"),
    ("client install", "install MCP client config backup"),
    ("impact analysis", "impact callers callees affected files"),
    ("symbol search", "FTS5 search symbols fallback LIKE"),
]

# Real design facts from this project. Seeded into a throwaway benchmark DB so
# results do not depend on a developer's local memory file.
MEMORY_SEEDS = [
    (
        "Context packs reserve memory",
        "Each pack reserves about 25 percent of its token budget for layered memory before code.",
        "decision",
        ["context", "budget", "memory"],
    ),
    (
        "Incremental indexing signals",
        "Sync compares size and mtime, then SHA-256 before parsing a changed file.",
        "decision",
        ["index", "sync", "hash"],
    ),
    (
        "Layered memory model",
        "L0 episodes, L1 facts, L2 decisions and patterns, L3 SOPs and skills. Duplicates merge by body hash.",
        "pattern",
        ["memory", "layer", "dedupe"],
    ),
    (
        "Installer safety",
        "Client installers write idempotent entries, create timestamped backups, and never store secrets.",
        "decision",
        ["install", "client", "config", "backup"],
    ),
    (
        "Impact traversal",
        "Impact analysis follows callers and callees breadth-first to a maximum depth of four.",
        "fact",
        ["impact", "callers", "callees"],
    ),
    (
        "Search fallback",
        "FTS5 prefix queries are used when available; a LIKE scan is the fallback for portability.",
        "pattern",
        ["search", "fts5", "fallback"],
    ),
]


def display_root(root: Path) -> str:
    try:
        return root.relative_to(ROOT).as_posix()
    except ValueError:
        return root.name


def read_tokens(path: Path) -> int:
    try:
        return estimate_tokens(path.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return 0


def run(root: Path, budget: int) -> dict[str, Any]:
    started = time.time()
    with tempfile.TemporaryDirectory(prefix="mneme-bench-") as tmp:
        db = Database(path=Path(tmp) / "mneme.db")
        db.open()
        try:
            indexer = Indexer(root, db=db, auto_sync=False)
            indexed = indexer.sync(force=True)
            memory = MemoryStore(db, root)
            for title, body, kind, tags in MEMORY_SEEDS:
                memory.remember(title, body, kind=kind, tags=tags)

            file_tokens = {
                row["path"]: read_tokens(root / row["path"])
                for row in db.file_rows().values()
            }
            repo_tokens = sum(file_tokens.values())
            repo_files = len(file_tokens)

            tasks = []
            for label, query in TASKS:
                pack = indexer.pack(query, budget=budget, include_memory=True)
                hits = db.search_symbols(query, limit=14)
                files = sorted({hit["file_path"] for hit in hits if hit.get("file_path")})
                grep_tokens = min(repo_tokens, sum(file_tokens.get(path, 0) for path in files))
                pack_files = sorted({item["path"] for item in pack.symbols if item.get("path")})
                pack_calls = 1
                grep_calls = 1 + len(files) if files else 0
                tasks.append(
                    {
                        "label": label,
                        "query": query,
                        "pack_tokens": pack.tokens,
                        "pack_symbols": len(pack.symbols),
                        "pack_files": len(pack_files),
                        "pack_calls": pack_calls,
                        "grep_read_files": len(files),
                        "grep_read_tokens": grep_tokens,
                        "grep_read_calls": grep_calls,
                        "repo_tokens": repo_tokens,
                        "reduction_vs_repo_pct": round(100 * (1 - pack.tokens / repo_tokens), 1)
                        if repo_tokens
                        else 0.0,
                        "reduction_vs_grep_pct": round(100 * (1 - pack.tokens / grep_tokens), 1)
                        if grep_tokens
                        else 0.0,
                        "truncated": pack.truncated,
                    }
                )

            sum_pack = sum(item["pack_tokens"] for item in tasks)
            sum_grep = sum(item["grep_read_tokens"] for item in tasks)
            sum_calls_pack = sum(item["pack_calls"] for item in tasks)
            sum_calls_grep = sum(item["grep_read_calls"] for item in tasks)
            summary = {
                "mean_pack_tokens": round(sum_pack / len(tasks), 1),
                "mean_reduction_vs_repo_pct": round(
                    sum(item["reduction_vs_repo_pct"] for item in tasks) / len(tasks), 1
                ),
                "mean_reduction_vs_grep_pct": round(
                    sum(item["reduction_vs_grep_pct"] for item in tasks) / len(tasks), 1
                ),
                "aggregate_reduction_vs_grep_pct": round(100 * (1 - sum_pack / sum_grep), 1)
                if sum_grep
                else 0.0,
                "calls_pack": sum_calls_pack,
                "calls_grep": sum_calls_grep,
                "call_reduction_pct": round(100 * (1 - sum_calls_pack / sum_calls_grep), 1)
                if sum_calls_grep
                else 0.0,
            }
            return {
                "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "mneme_version": VERSION,
                "python": platform.python_version(),
                "platform": platform.platform(),
                "root": display_root(root),
                "budget": budget,
                "elapsed_seconds": round(time.time() - started, 3),
                "index": {
                    "scanned": indexed["scanned"],
                    "symbols": indexed["counts"]["symbols"],
                    "edges": indexed["counts"]["edges"],
                },
                "repo_files": repo_files,
                "repo_tokens": repo_tokens,
                "tasks": tasks,
                "summary": summary,
            }
        finally:
            db.close()


def print_table(result: dict[str, Any]) -> None:
    print("MnemeGraph token benchmark")
    print(
        f"root={result['root']}  files={result['repo_files']}  "
        f"symbols={result['index']['symbols']}  repo_tokens={result['repo_tokens']}"
    )
    print()
    print(f"{'task':<18}{'pack':>9}{'grep+read':>12}{'whole repo':>13}{'saved':>9}{'calls':>8}")
    for item in result["tasks"]:
        print(
            f"{item['label']:<18}{item['pack_tokens']:>9}{item['grep_read_tokens']:>12}"
            f"{item['repo_tokens']:>13}{str(item['reduction_vs_grep_pct']) + '%':>9}"
            f"{str(item['pack_calls']) + '/' + str(item['grep_read_calls']):>8}"
        )
    summary = result["summary"]
    print()
    print(
        f"aggregate: {summary['aggregate_reduction_vs_grep_pct']}% fewer tokens than "
        f"grep+read, {summary['call_reduction_pct']}% fewer tool calls "
        f"({summary['calls_pack']} vs {summary['calls_grep']}); "
        f"mean pack size {summary['mean_pack_tokens']} tokens"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        default=str(DEFAULT_CORPUS),
        help="Repository to benchmark (default: the shipped mneme_graph package)",
    )
    parser.add_argument("--budget", type=int, default=1200)
    parser.add_argument("--output", default=str(ROOT / "benchmarks" / "results.json"))
    args = parser.parse_args(argv)
    result = run(Path(args.root).expanduser().resolve(), args.budget)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print_table(result)
    print(f"\nwrote {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
