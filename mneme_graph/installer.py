"""Idempotent MCP client configuration with backups. No secrets are stored."""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
import time
from pathlib import Path
from typing import Any

SERVER_NAME = "mneme-graph"
READ_TOOLS = ["mneme_pack", "mneme_search", "mneme_impact", "mneme_recall", "mneme_status"]
ALL_TOOLS = READ_TOOLS + ["mneme_remember", "mneme_index", "mneme_consolidate", "mneme_forget"]
MARK_START = "# >>> mneme-graph >>>"
MARK_END = "# <<< mneme-graph <<<"


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def server_spec(root: str | Path | None = None) -> dict[str, Any]:
    launcher = repo_root() / "scripts" / "mneme_mcp.py"
    if launcher.exists():
        args = [str(launcher)]
    else:
        args = ["-m", "mneme_graph.mcp_server"]
    if root:
        args.extend(["--root", str(Path(root).resolve())])
    return {"command": sys.executable, "args": args}


def _user_home() -> Path:
    return Path(os.environ.get("HOME") or Path.home())


def target_path(target: str, scope: str = "user") -> Path:
    home = _user_home()
    if scope == "project":
        base = Path.cwd()
        return {
            "qoder": base / ".qoder" / "settings.json",
            "claude": base / ".mcp.json",
            "cursor": base / ".cursor" / "mcp.json",
            "gemini": base / ".gemini" / "settings.json",
            "vscode": base / ".vscode" / "mcp.json",
            "opencode": base / "opencode.json",
            "codex": base / ".codex" / "config.toml",
        }[target]
    return {
        "qoder": home / ".qoder" / "settings.json",
        "claude": home / ".claude.json",
        "cursor": home / ".cursor" / "mcp.json",
        "gemini": home / ".gemini" / "settings.json",
        "vscode": home / "AppData" / "Roaming" / "Code" / "User" / "mcp.json"
        if os.name == "nt"
        else home / ".config" / "Code" / "User" / "mcp.json",
        "opencode": home / ".config" / "opencode" / "opencode.json",
        "codex": home / ".codex" / "config.toml",
    }[target]


def _backup(path: Path) -> Path:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup = path.with_name(path.name + f".mneme-bak-{stamp}")
    shutil.copy2(path, backup)
    return backup


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    os.replace(tmp, path)


def _load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return {}
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError(f"{path} does not contain a JSON object")
    return data


def _json_entry(target: str, spec: dict[str, Any]) -> dict[str, Any]:
    if target == "opencode":
        return {
            "type": "local",
            "command": [spec["command"], *spec["args"]],
            "enabled": True,
            "environment": {},
        }
    if target == "vscode":
        return {"type": "stdio", "command": spec["command"], "args": spec["args"], "env": {}}
    entry = {"command": spec["command"], "args": spec["args"]}
    if target == "qoder":
        entry["alwaysAllow"] = READ_TOOLS
    return entry


def _json_parent(target: str) -> str:
    if target == "opencode":
        return "mcp"
    if target == "vscode":
        return "servers"
    return "mcpServers"


def install(
    target: str,
    scope: str = "user",
    path: str | Path | None = None,
    root: str | Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    if target == "all":
        return install_all(scope=scope, root=root, dry_run=dry_run)
    if target not in {"qoder", "claude", "cursor", "gemini", "vscode", "opencode", "codex"}:
        raise ValueError(f"unknown target: {target}")
    config_path = Path(path).expanduser().resolve() if path else target_path(target, scope)
    spec = server_spec(root)
    entry = _json_entry(target, spec)
    result: dict[str, Any] = {
        "target": target,
        "scope": scope,
        "path": str(config_path),
        "dry_run": dry_run,
        "server": entry,
    }
    if target == "codex":
        return _install_codex(config_path, spec, result, dry_run)

    data = _load_json(config_path)
    parent = data.setdefault(_json_parent(target), {})
    if not isinstance(parent, dict):
        raise ValueError(f"{config_path}: '{_json_parent(target)}' is not an object")
    existed = SERVER_NAME in parent
    parent[SERVER_NAME] = entry
    result["action"] = "updated" if existed else "created"
    if not dry_run:
        if config_path.exists():
            result["backup"] = str(_backup(config_path))
        _write_text(config_path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return result


def _install_codex(path: Path, spec: dict[str, Any], result: dict[str, Any], dry_run: bool) -> dict[str, Any]:
    existing = path.read_text(encoding="utf-8") if path.exists() else ""
    block = _codex_block(spec)
    updated = _strip_codex_block(existing).rstrip() + ("\n\n" if existing.strip() else "") + block + "\n"
    result["action"] = "updated" if MARK_START in existing else "created"
    if not dry_run:
        if path.exists():
            result["backup"] = str(_backup(path))
        _write_text(path, updated)
    return result


def _codex_block(spec: dict[str, Any]) -> str:
    args = ", ".join(json.dumps(a) for a in spec["args"])
    return (
        f"{MARK_START}\n"
        f"[mcp_servers.{SERVER_NAME}]\n"
        f"command = {json.dumps(spec['command'])}\n"
        f"args = [{args}]\n"
        f"{MARK_END}\n"
    )


def _strip_codex_block(text: str) -> str:
    return re.sub(
        r"(?ms)^" + re.escape(MARK_START) + r".*?^" + re.escape(MARK_END) + r"\s*\n?",
        "",
        text,
    )


def uninstall(
    target: str,
    scope: str = "user",
    path: str | Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    if target == "all":
        results = []
        for name in ("qoder", "claude", "cursor", "gemini", "vscode", "opencode", "codex"):
            try:
                results.append(uninstall(name, scope=scope, dry_run=dry_run))
            except Exception as exc:
                results.append({"target": name, "error": str(exc)})
        return {"results": results}
    config_path = Path(path).expanduser().resolve() if path else target_path(target, scope)
    result: dict[str, Any] = {"target": target, "path": str(config_path), "dry_run": dry_run}
    if not config_path.exists():
        result["action"] = "not-present"
        return result
    if target == "codex":
        text = config_path.read_text(encoding="utf-8")
        if MARK_START not in text:
            result["action"] = "not-present"
            return result
        result["action"] = "removed"
        if not dry_run:
            result["backup"] = str(_backup(config_path))
            _write_text(config_path, _strip_codex_block(text).rstrip() + "\n")
        return result

    data = _load_json(config_path)
    parent = data.get(_json_parent(target))
    if not isinstance(parent, dict) or SERVER_NAME not in parent:
        result["action"] = "not-present"
        return result
    del parent[SERVER_NAME]
    if not parent:
        data.pop(_json_parent(target), None)
    result["action"] = "removed"
    if not dry_run:
        result["backup"] = str(_backup(config_path))
        _write_text(config_path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return result


def install_all(
    scope: str = "user",
    root: str | Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    results = []
    for name in ("qoder", "claude", "cursor", "gemini", "vscode", "opencode", "codex"):
        path = target_path(name, scope)
        if not path.exists() and not dry_run:
            results.append({"target": name, "path": str(path), "action": "skipped (not installed)"})
            continue
        try:
            results.append(install(name, scope=scope, root=root, dry_run=dry_run))
        except Exception as exc:
            results.append({"target": name, "path": str(path), "error": str(exc)})
    return {"results": results}


def status(scope: str = "user") -> dict[str, Any]:
    out = {}
    for name in ("qoder", "claude", "cursor", "gemini", "vscode", "opencode", "codex"):
        path = target_path(name, scope)
        configured = False
        if path.exists():
            try:
                text = path.read_text(encoding="utf-8")
                if name == "codex":
                    configured = MARK_START in text
                else:
                    data = json.loads(text) if text.strip() else {}
                    parent = data.get(_json_parent(name), {}) if isinstance(data, dict) else {}
                    configured = isinstance(parent, dict) and SERVER_NAME in parent
            except Exception:
                configured = False
        out[name] = {"path": str(path), "exists": path.exists(), "configured": configured}
    return out
