#!/usr/bin/env python3
"""Entry point for the MnemeGraph composite GitHub Action."""

from __future__ import annotations

import io
import json
import os
import sys
import uuid
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

COMMANDS = ("pack", "index", "search", "impact", "status")
NEEDS_QUERY = ("pack", "search", "impact")
MAX_BUDGET = 32000
MAX_RESULT_CHARS = 6000


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _integer(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = _env(name)
    if not raw:
        return default
    label = name.removeprefix("INPUT_").lower()
    try:
        value = int(raw)
    except ValueError:
        raise ValueError(f"input '{label}' must be an integer, got {raw!r}")
    if value < minimum or value > maximum:
        raise ValueError(f"input '{label}' must be between {minimum} and {maximum}, got {value}")
    return value


def resolve_root(workspace: str, working_directory: str) -> Path:
    base = Path(workspace or os.getcwd()).resolve()
    if not base.is_dir():
        raise ValueError(f"workspace directory does not exist: {base}")
    root = (base / working_directory).resolve() if working_directory else base
    if not root.is_dir():
        raise ValueError(f"working-directory does not exist: {root}")
    try:
        root.relative_to(base)
    except ValueError:
        raise ValueError(f"working-directory must stay inside the workspace: {root}")
    return root


def build_argv(command: str, root: Path) -> list[str]:
    query = _env("INPUT_QUERY")
    if command in NEEDS_QUERY and not query:
        raise ValueError(f"input 'query' is required for command '{command}'")

    argv = ["--root", str(root), command]
    if command == "pack":
        budget = _integer("INPUT_BUDGET", 1200, 100, MAX_BUDGET)
        argv += [query, "--budget", str(budget)]
    elif command == "search":
        limit = _integer("INPUT_LIMIT", 10, 1, 100)
        argv += [query, "--limit", str(limit)]
    elif command == "impact":
        depth = _integer("INPUT_DEPTH", 2, 1, 8)
        argv += [query, "--depth", str(depth)]
    return argv + ["--json"]


def write_output(name: str, value: str) -> None:
    target = os.environ.get("GITHUB_OUTPUT")
    if not target:
        return
    delimiter = f"mneme_{uuid.uuid4().hex}"
    with open(target, "a", encoding="utf-8", newline="\n") as handle:
        handle.write(f"{name}<<{delimiter}\n{value}\n{delimiter}\n")


def write_summary(markdown: str) -> None:
    target = os.environ.get("GITHUB_STEP_SUMMARY")
    if not target:
        return
    with open(target, "a", encoding="utf-8", newline="\n") as handle:
        handle.write(markdown.rstrip() + "\n")


def _fenced(text: str) -> str:
    fence = "~~~"
    while fence in text:
        fence += "~"
    body = text[:MAX_RESULT_CHARS]
    if len(text) > MAX_RESULT_CHARS:
        body += "\n\n[truncated in the job summary; read the full text from the action output]"
    return f"{fence}markdown\n{body}\n{fence}"


def _counts_line(result: dict[str, Any]) -> str:
    counts = result.get("counts", {})
    return f"{counts.get('files', 0)} files · {counts.get('symbols', 0)} symbols · {counts.get('edges', 0)} edges"


def build_summary(command: str, root: Path, result: Any) -> str:
    lines = [f"## MnemeGraph `{command}`", "", f"Repository: `{root}`", ""]

    if command == "pack" and isinstance(result, dict):
        lines += [
            f"**{result.get('tokens', 0)} / {result.get('budget', 0)} tokens** · "
            f"{len(result.get('symbols', []))} symbols · {len(result.get('memories', []))} memories"
            + (" · truncated" if result.get("truncated") else ""),
            "",
        ]
        text = result.get("text")
        if isinstance(text, str) and text:
            lines += [_fenced(text), ""]
    elif command in {"index", "status"} and isinstance(result, dict):
        if command == "index":
            lines += [
                f"Indexed {result.get('indexed', 0)} · unchanged {result.get('unchanged', 0)} · "
                f"removed {result.get('removed', 0)} in {result.get('seconds', 0)}s",
                "",
            ]
        lines += [f"Graph: {_counts_line(result)}", ""]
        if command == "status":
            memory = result.get("memory", {})
            if memory:
                layers = ", ".join(f"{key} {value}" for key, value in sorted(memory.get("by_layer", {}).items()))
                lines += [
                    f"Memory: {memory.get('active', 0)} active · {memory.get('bytes', 0)} bytes"
                    + (f" · layers {layers}" if layers else ""),
                    "",
                ]
        errors = result.get("errors") or []
        if errors:
            lines += [f"Warnings: {len(errors)}", ""]
    elif command == "search" and isinstance(result, list):
        lines += [f"**{len(result)} hit(s)**", ""]
        for hit in result[:10]:
            lines.append(
                f"- `{hit.get('file_path')}:{hit.get('start_line')}` — {hit.get('qualname')} "
                f"({hit.get('kind')}, score {hit.get('score')})"
            )
        if len(result) > 10:
            lines += ["", f"_Showing 10 of {len(result)} hits._"]
        lines.append("")
    elif command == "impact" and isinstance(result, dict):
        root_symbol = result.get("root", {})
        lines += [
            f"Root: `{root_symbol.get('qualname')}` ({root_symbol.get('path')}:{root_symbol.get('line')})",
            "",
            f"Affected files: **{len(result.get('affected_files', []))}**",
            "",
        ]
        for path in result.get("affected_files", [])[:10]:
            lines.append(f"- `{path}`")
        lines.append("")

    lines += ["_Generated by [MnemeGraph](https://github.com/dirty1234dirty-dev/mneme-graph)._"]
    return "\n".join(lines)


def emit_error(message: str) -> None:
    print(f"::error title=MnemeGraph Action::{message}", file=sys.stderr)


def main() -> int:
    command = _env("INPUT_COMMAND", "pack").lower() or "pack"
    if command not in COMMANDS:
        emit_error(f"input 'command' must be one of: {', '.join(COMMANDS)}")
        return 1

    workspace = os.environ.get("GITHUB_WORKSPACE") or os.getcwd()
    try:
        root = resolve_root(workspace, _env("INPUT_WORKING_DIRECTORY"))
        argv = build_argv(command, root)
    except ValueError as exc:
        emit_error(str(exc))
        return 1

    from mneme_graph.cli import main as cli_main

    buffer = io.StringIO()
    with redirect_stdout(buffer):
        try:
            code = cli_main(argv)
        except SystemExit as exc:
            code = int(exc.code or 0)
    if code != 0:
        emit_error(f"mneme {command} exited with code {code}")
        return code

    raw = buffer.getvalue()
    try:
        result = json.loads(raw)
    except json.JSONDecodeError:
        print(raw, end="")
        emit_error(f"could not parse JSON output from mneme {command}")
        return 1

    tokens = str(result.get("tokens", "")) if command == "pack" and isinstance(result, dict) else ""
    budget = str(result.get("budget", "")) if command == "pack" and isinstance(result, dict) else ""

    write_output("command", command)
    write_output("result", json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    write_output("tokens", tokens)
    write_output("budget", budget)
    write_summary(build_summary(command, root, result))

    if command == "pack":
        print(
            f"MnemeGraph pack: {tokens}/{budget} tokens, "
            f"{len(result.get('symbols', []))} symbols, {len(result.get('memories', []))} memories"
        )
    elif command in {"index", "status"}:
        print(f"MnemeGraph {command}: {_counts_line(result)}")
    elif command == "impact" and isinstance(result, dict):
        print(f"MnemeGraph impact: {len(result.get('affected_files', []))} affected file(s)")
    else:
        print(f"MnemeGraph {command}: {len(result)} result(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
