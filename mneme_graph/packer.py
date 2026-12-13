"""Turn a task into a small, ranked, token-budgeted context pack."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .config import MAX_SNIPPET_CHARS, estimate_tokens, repo_label
from .db import Database
from .memory import MemoryStore, format_memories
from .models import PackResult


class ContextPacker:
    def __init__(self, db: Database, root: str | Path):
        self.db = db
        self.root = Path(root).resolve()
        self.memory = MemoryStore(db, self.root)

    def pack(self, task: str, budget: int = 1200, include_memory: bool = True) -> PackResult:
        task = (task or "").strip()
        budget = max(200, min(int(budget), 8000))
        memory_budget = min(360, max(120, budget // 4)) if include_memory else 0

        memories = self.memory.recall(task, limit=8) if include_memory else []
        memory_text = format_memories(memories, budget=memory_budget)
        used_memory = [m for m in memories if f"- [{m['layer']}/{m['kind']}] {m['title']}" in memory_text]
        if used_memory:
            self.memory.touch([m["id"] for m in used_memory])

        candidates = self._candidates(task)
        header = [
            "# MnemeGraph context pack",
            f"Task: {task}",
            f"Repo: {repo_label(self.root)} | Budget: ~{budget} tok | Retrieval: code graph + layered memory",
        ]
        base_parts = ["\n".join(header)]
        if memory_text:
            base_parts.append(memory_text)
        base_used = estimate_tokens("\n\n".join(base_parts))
        used = base_used
        chosen: list[dict[str, Any]] = []
        sections: list[str] = []
        costs: list[int] = []
        truncated = False

        # Reserve room for graph links and the footer so the final pack stays
        # inside the requested budget instead of overshooting it.
        reserve = 140
        selection_limit = max(0, budget - reserve)

        for candidate in candidates:
            if used >= selection_limit:
                truncated = True
                break
            code = _clip_code(candidate.get("code", ""), MAX_SNIPPET_CHARS)
            section = self._section(candidate, code)
            cost = estimate_tokens(section)
            if used + cost > selection_limit:
                remaining = max(0, selection_limit - used - estimate_tokens(self._section(candidate, "")))
                if remaining < 30:
                    truncated = True
                    continue
                code = _clip_code(code, remaining * 4)
                section = self._section(candidate, code)
                cost = estimate_tokens(section)
                truncated = True
                if used + cost > selection_limit:
                    continue
            sections.append(section)
            costs.append(cost)
            used += cost
            chosen.append(
                {
                    "id": candidate.get("id"),
                    "name": candidate.get("name"),
                    "qualname": candidate.get("qualname"),
                    "kind": candidate.get("kind"),
                    "path": candidate.get("file_path", ""),
                    "start_line": candidate.get("start_line"),
                    "end_line": candidate.get("end_line"),
                    "score": candidate.get("score", 0),
                    "tokens": cost,
                }
            )

        fallback = (
            "No indexed symbols matched this task. Run `python -m mneme_graph index` "
            "or pass a more concrete symbol, file, or behavior name."
        )

        def assemble() -> str:
            parts = list(base_parts)
            parts.extend(sections)
            links = self._links(chosen)
            if links:
                parts.append(links)
            if not chosen and not memory_text:
                parts.append(fallback)
            parts.append(
                f"_{len(chosen)} symbols, ~{used} tokens"
                + (" (trimmed to budget)" if truncated else "")
                + ". Use mneme_impact for callers/callees and mneme_remember for decisions._"
            )
            return "\n\n".join(parts)

        text = assemble()
        while chosen and estimate_tokens(text) > budget:
            chosen.pop()
            sections.pop()
            used -= costs.pop()
            truncated = True
            text = assemble()

        return PackResult(
            text=text,
            tokens=estimate_tokens(text),
            budget=budget,
            repo=repo_label(self.root),
            symbols=chosen,
            memories=used_memory,
            truncated=truncated,
        )

    def _candidates(self, task: str) -> list[dict[str, Any]]:
        found = self.db.search_symbols(task, limit=14)
        if len(found) < 4:
            extra: list[dict[str, Any]] = []
            for term in re.findall(r"[A-Za-z0-9_$]+", task):
                if len(term) > 2:
                    extra.extend(self.db.search_symbols(term, limit=4))
            merged: dict[Any, dict[str, Any]] = {item.get("id"): item for item in found}
            for item in extra:
                merged.setdefault(item.get("id"), item)
            found = sorted(merged.values(), key=lambda x: -x.get("score", 0))

        selected: dict[Any, dict[str, Any]] = {item.get("id"): item for item in found}
        for seed in found[:6]:
            seed_id = seed.get("id")
            if seed_id is None:
                continue
            for direction in ("callers", "callees"):
                rows = getattr(self.db, direction)(int(seed_id))[:5]
                for row in rows:
                    if row.get("id") is None or row.get("id") in selected:
                        continue
                    row = dict(row)
                    row["score"] = round(float(seed.get("score", 0)) * (0.28 if direction == "callers" else 0.22), 3)
                    row["relation"] = f"{direction[:-1]} of {seed.get('qualname')}"
                    selected[row["id"]] = row
        return sorted(selected.values(), key=lambda x: -float(x.get("score", 0)))

    def _section(self, symbol: dict[str, Any], code: str) -> str:
        path = symbol.get("file_path", "")
        start = symbol.get("start_line") or 1
        end = symbol.get("end_line") or start
        head = f"### `{path}:{start}-{end}` — {symbol.get('qualname')} ({symbol.get('kind')})"
        lines = [head]
        signature = (symbol.get("signature") or "").strip()
        if signature:
            lines.append(f"`{signature[:220]}`")
        doc = (symbol.get("doc") or "").strip()
        if doc:
            lines.append(doc[:360])
        if code:
            fence = "~~~" if "```" in code else "```"
            lang = symbol.get("file_lang") or symbol.get("lang") or ""
            lines.append(f"{fence}{lang}\n{code.rstrip()}\n{fence}")
        return "\n".join(lines)

    def _links(self, chosen: list[dict[str, Any]]) -> str:
        ids = [item["id"] for item in chosen if item.get("id") is not None]
        if len(ids) < 2:
            return ""
        lines = ["## Graph links"]
        seen: set[str] = set()
        count = 0
        for symbol_id in ids[:5]:
            for caller in self.db.callers(int(symbol_id))[:4]:
                key = f"{caller.get('qualname')} -> {self._name_for(symbol_id)}"
                if key in seen:
                    continue
                seen.add(key)
                lines.append(f"- {key}  (`{caller.get('file_path')}:{caller.get('line')}`)")
                count += 1
        return "\n".join(lines) if count else ""

    def _name_for(self, symbol_id: int) -> str:
        symbol = self.db.get_symbol(int(symbol_id))
        return symbol.get("qualname", "?") if symbol else "?"


def _clip_code(code: str, limit: int) -> str:
    code = (code or "").strip("\n")
    if len(code) <= limit:
        return code
    clipped = code[: max(0, limit)]
    newline = clipped.rfind("\n")
    if newline > limit * 0.6:
        clipped = clipped[:newline]
    return clipped.rstrip() + "\n# … trimmed by MnemeGraph"
