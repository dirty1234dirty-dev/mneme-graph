"""Repository scanner, incremental indexer, search, and impact analysis."""

from __future__ import annotations

import hashlib
import os
import time
from pathlib import Path
from typing import Any, Callable

from .config import (
    IGNORE_DIRS,
    MAX_FILE_BYTES,
    VERSION,
    auto_sync_enabled,
    detect_language,
    ensure_data_dir,
    is_indexable,
    repo_label,
)
from .db import Database
from .parser import parse_file


class Indexer:
    def __init__(self, root: str | Path, db: Database | None = None, auto_sync: bool | None = None):
        self.root = Path(root).resolve()
        ensure_data_dir(self.root)
        self.db = db or Database(root=self.root)
        self.auto_sync = auto_sync if auto_sync is not None else auto_sync_enabled()
        self._last_check = 0.0
        self._last_result: dict[str, Any] | None = None

    # ------------------------------------------------------------- scanning
    def iter_files(self) -> list[tuple[str, Path, os.stat_result]]:
        found: list[tuple[str, Path, os.stat_result]] = []
        for current, dirs, files in os.walk(self.root):
            dirs[:] = sorted(d for d in dirs if d not in IGNORE_DIRS and not d.startswith(".mneme"))
            base = Path(current)
            for name in sorted(files):
                path = base / name
                if not is_indexable(path):
                    continue
                try:
                    stat = path.stat()
                except OSError:
                    continue
                if stat.st_size > MAX_FILE_BYTES:
                    continue
                if _looks_binary(path):
                    continue
                rel = path.relative_to(self.root).as_posix()
                found.append((rel, path, stat))
        return found

    def sync(
        self,
        force: bool = False,
        progress: Callable[[str], None] | None = None,
    ) -> dict[str, Any]:
        started = time.time()
        existing = self.db.file_rows()
        found = self.iter_files()
        current_paths = {rel for rel, _, _ in found}
        removed = [path for path in existing if path not in current_paths]
        for path in removed:
            self.db.delete_file(path)

        indexed = 0
        unchanged = 0
        errors: list[str] = []
        for rel, path, stat in found:
            previous = existing.get(rel)
            if (
                not force
                and previous is not None
                and int(previous["size"]) == stat.st_size
                and abs(float(previous["mtime"]) - stat.st_mtime) < 1e-6
            ):
                unchanged += 1
                continue
            try:
                raw = path.read_bytes()
                digest = hashlib.sha256(raw).hexdigest()
            except OSError as exc:
                errors.append(f"{rel}: {exc}")
                continue
            if not force and previous is not None and previous["sha256"] == digest:
                self.db.touch_file(rel, stat.st_size, stat.st_mtime)
                unchanged += 1
                continue
            try:
                parsed = parse_file(path, rel)
            except Exception as exc:  # a broken file must not abort the whole index
                errors.append(f"{rel}: parser error: {exc}")
                continue
            self.db.replace_file(
                path=rel,
                lang=parsed.lang or detect_language(path) or "text",
                size=stat.st_size,
                mtime=stat.st_mtime,
                sha256=digest,
                indexed_at=time.time(),
                symbols=parsed.symbols,
                imports=parsed.imports,
                calls=parsed.calls,
            )
            indexed += 1
            if progress:
                progress(rel)

        resolved = self.db.resolve_call_edges()
        now = time.time()
        self.db.set_meta("version", VERSION)
        self.db.set_meta("root", str(self.root))
        self.db.set_meta("repo", repo_label(self.root))
        self.db.set_meta("last_sync", str(now))
        self.db.set_meta("last_sync_files", str(len(found)))
        self.db.set_meta("last_sync_indexed", str(indexed))
        self._last_check = now
        result = {
            "root": str(self.root),
            "repo": repo_label(self.root),
            "scanned": len(found),
            "indexed": indexed,
            "unchanged": unchanged,
            "removed": len(removed),
            "resolved_edges": resolved,
            "errors": errors,
            "seconds": round(time.time() - started, 3),
            "counts": self.db.counts(),
        }
        self._last_result = result
        return result

    def ensure_synced(self) -> dict[str, Any] | None:
        if not self.auto_sync:
            return None
        now = time.time()
        if now - self._last_check < 1.0:
            return None
        try:
            return self.sync(force=False)
        except Exception:
            return None

    # --------------------------------------------------------------- search
    def search(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        self.ensure_synced()
        return self.db.search_symbols(query, limit=limit)

    def symbol(self, name: str, path: str | None = None) -> dict[str, Any] | None:
        self.ensure_synced()
        found = self.db.find_symbols(name, path=path)
        if found:
            return found[0]
        results = self.db.search_symbols(name, limit=1)
        return results[0] if results else None

    def impact(self, name: str, depth: int = 2) -> dict[str, Any] | None:
        self.ensure_synced()
        root = self.symbol(name)
        if not root:
            return None
        depth = max(1, min(int(depth), 4))
        up: list[dict[str, Any]] = []
        down: list[dict[str, Any]] = []
        seen = {root.get("id")}
        frontier = [root]

        def add_node(node: dict[str, Any], direction: str, at_depth: int) -> None:
            item = {
                "id": node.get("id"),
                "name": node.get("name") or node.get("qualname"),
                "qualname": node.get("qualname"),
                "kind": node.get("kind"),
                "path": node.get("file_path", ""),
                "line": node.get("line") or node.get("start_line"),
                "depth": at_depth,
                "direction": direction,
            }
            (up if direction == "caller" else down).append(item)

        for level in range(1, depth + 1):
            next_frontier: list[dict[str, Any]] = []
            for node in frontier:
                symbol_id = node.get("id")
                if symbol_id is None:
                    continue
                for caller in self.db.callers(int(symbol_id)):
                    if caller.get("id") in seen:
                        continue
                    seen.add(caller.get("id"))
                    add_node(caller, "caller", level)
                    next_frontier.append(caller)
                for callee in self.db.callees(int(symbol_id)):
                    if callee.get("id") is not None and callee.get("id") in seen:
                        continue
                    if callee.get("id") is not None:
                        seen.add(callee.get("id"))
                    add_node(callee, "callee", level)
                    if callee.get("id") is not None:
                        next_frontier.append(callee)
            frontier = next_frontier

        files = sorted({item["path"] for item in up + down if item.get("path")})
        return {
            "root": {
                "name": root.get("name"),
                "qualname": root.get("qualname"),
                "kind": root.get("kind"),
                "path": root.get("file_path"),
                "line": root.get("start_line"),
            },
            "callers": up,
            "callees": down,
            "affected_files": files,
            "depth": depth,
        }

    def status(self) -> dict[str, Any]:
        counts = self.db.counts()
        meta = self.db.all_meta()
        last_sync = float(meta.get("last_sync", "0") or 0)
        return {
            "version": meta.get("version", VERSION),
            "root": str(self.root),
            "repo": repo_label(self.root),
            "indexed": bool(counts["files"]),
            "counts": counts,
            "languages": self.db.languages(),
            "db_bytes": self.db.size_bytes(),
            "last_sync": last_sync,
            "age_seconds": round(time.time() - last_sync, 1) if last_sync else None,
            "fts": self.db.fts_enabled,
            "auto_sync": self.auto_sync,
        }

    def pack(self, task: str, budget: int = 1200, include_memory: bool = True):
        from .packer import ContextPacker

        self.ensure_synced()
        return ContextPacker(self.db, self.root).pack(task, budget=budget, include_memory=include_memory)


def _looks_binary(path: Path) -> bool:
    try:
        with path.open("rb") as handle:
            chunk = handle.read(4096)
    except OSError:
        return True
    return b"\x00" in chunk
