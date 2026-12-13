"""Layered, deduplicated, traceable project memory."""

from __future__ import annotations

import hashlib
import math
import re
import time
from pathlib import Path
from typing import Any

from .config import estimate_tokens, repo_label
from .db import Database
from .models import MemoryRecord

LAYERS = {
    "episode": "L0",
    "fact": "L1",
    "decision": "L2",
    "pattern": "L2",
    "sop": "L3",
    "skill": "L3",
}
LAYER_WEIGHT = {"L0": 1.0, "L1": 2.0, "L2": 3.2, "L3": 4.0}


def _now() -> float:
    return time.time()


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _terms(query: str) -> list[str]:
    return [t for t in re.findall(r"[A-Za-z0-9_$\u4e00-\u9fff]+", query.lower()) if len(t) > 1]


def _tags(value: str | list[str] | tuple[str, ...] | None) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        parts = re.split(r"[,\s]+", value.strip())
    else:
        parts = list(value)
    seen: list[str] = []
    for part in parts:
        part = part.strip().strip("#")
        if part and part not in seen:
            seen.append(part)
    return ",".join(seen)


class MemoryStore:
    def __init__(self, db: Database, root: str | Path | None = None):
        self.db = db
        self.root = Path(root).resolve() if root else None

    def remember(
        self,
        title: str,
        body: str,
        kind: str = "fact",
        layer: str | None = None,
        tags: str | list[str] | None = None,
        confidence: float = 0.8,
        source: str = "agent",
        supersedes: str = "",
    ) -> tuple[MemoryRecord, bool]:
        title = (title or "").strip()
        body = (body or "").strip()
        if not title and not body:
            raise ValueError("memory needs a title or body")
        if not title:
            title = body.splitlines()[0][:100]
        kind = (kind or "fact").strip().lower()
        layer = (layer or LAYERS.get(kind, "L1")).upper()
        if layer not in LAYER_WEIGHT:
            raise ValueError("layer must be L0, L1, L2, or L3")
        confidence = max(0.0, min(1.0, float(confidence)))
        digest = hashlib.sha256(_norm(body or title).encode("utf-8")).hexdigest()
        now = _now()
        existing = self.db.find_memory_by_hash(digest)

        if existing is not None:
            merged_tags = _tags(",".join([existing.tags, _tags(tags)]))
            merged_source = existing.source
            if source and source not in merged_source:
                merged_source = ", ".join(x for x in [existing.source, source] if x)
            self.db.update_memory(
                existing.id,
                title=title if len(title) > len(existing.title) else existing.title,
                body=body if len(body) > len(existing.body) else existing.body,
                tags=merged_tags,
                confidence=max(existing.confidence, confidence),
                source=merged_source,
                updated_at=now,
                archived=0,
                layer=layer,
                kind=kind,
            )
            return self.db.get_memory(existing.id) or existing, False

        memory = MemoryRecord(
            id="mem_" + digest[:12],
            layer=layer,
            kind=kind,
            title=title[:240],
            body=body,
            tags=_tags(tags),
            confidence=confidence,
            source=source,
            repo=repo_label(self.root) if self.root else "",
            created_at=now,
            updated_at=now,
            last_used=now,
            uses=0,
            archived=0,
            hash=digest,
            supersedes=supersedes,
        )
        self.db.insert_memory(memory)
        if supersedes:
            self.forget(supersedes, reason=f"superseded by {memory.id}")
        return memory, True

    def recall(self, query: str, limit: int = 8, layer: str | None = None) -> list[dict[str, Any]]:
        memories = self.db.all_memories()
        if layer:
            memories = [m for m in memories if m.layer == layer.upper()]
        terms = _terms(query)
        now = _now()
        scored: list[tuple[float, MemoryRecord]] = []
        for memory in memories:
            title = memory.title.lower()
            body = memory.body.lower()
            tags = memory.tags.lower()
            score = LAYER_WEIGHT.get(memory.layer, 1.0) + memory.confidence * 2.0
            for term in terms:
                if term in title:
                    score += 9
                if term in tags:
                    score += 6
                if term in body:
                    score += 2
            if query and _norm(query) == _norm(memory.title):
                score += 12
            age_days = max(0.0, (now - memory.updated_at) / 86400)
            score += max(0.0, 2.5 - age_days / 45)
            score += min(2.5, math.log1p(memory.uses))
            if not terms:
                score += LAYER_WEIGHT.get(memory.layer, 1.0)
            if score > 0:
                scored.append((score, memory))
        scored.sort(key=lambda item: (-item[0], -item[1].updated_at))
        return [self._decorate(memory, score) for score, memory in scored[: max(1, limit)]]

    def touch(self, ids: list[str]) -> None:
        self.db.touch_memories(ids, _now())

    def forget(self, memory_id: str, reason: str = "forgotten") -> bool:
        memory = self.db.get_memory(memory_id)
        if not memory:
            return False
        self.db.update_memory(memory_id, archived=1, updated_at=_now(), source=(memory.source + f" | {reason}").strip())
        return True

    def consolidate(self, older_than_days: int = 180) -> dict[str, Any]:
        memories = self.db.all_memories()
        groups: dict[tuple[str, str, str], list[MemoryRecord]] = {}
        for memory in memories:
            key = (memory.layer, memory.kind, _norm(memory.title))
            groups.setdefault(key, []).append(memory)

        merged = 0
        archived_ids: list[str] = []
        for group in groups.values():
            if len(group) < 2:
                continue
            group.sort(key=lambda m: (-m.confidence, -m.uses, -len(m.body), -m.updated_at))
            keeper = group[0]
            bodies: list[str] = []
            tags: list[str] = []
            sources: list[str] = []
            for memory in group:
                if _norm(memory.body) not in {_norm(b) for b in bodies}:
                    bodies.append(memory.body)
                tags.extend(t for t in memory.tags.split(",") if t)
                if memory.source and memory.source not in sources:
                    sources.append(memory.source)
            body = "\n\n---\n\n".join(bodies)[:8000]
            self.db.update_memory(
                keeper.id,
                body=body,
                tags=_tags(tags),
                confidence=max(m.confidence for m in group),
                source=", ".join(sources),
                updated_at=_now(),
            )
            for memory in group[1:]:
                self.forget(memory.id, reason=f"consolidated into {keeper.id}")
                archived_ids.append(memory.id)
                merged += 1

        now = _now()
        stale = 0
        if older_than_days > 0:
            for memory in self.db.all_memories():
                age_days = (now - memory.updated_at) / 86400
                if (
                    memory.layer == "L1"
                    and memory.uses == 0
                    and memory.confidence < 0.7
                    and age_days > older_than_days
                ):
                    self.forget(memory.id, reason="stale low-confidence fact")
                    stale += 1

        return {
            "active_before": len(memories),
            "merged": merged,
            "archived_stale": stale,
            "active_after": len(self.db.all_memories()),
            "archived_ids": archived_ids,
        }

    def stats(self) -> dict[str, Any]:
        memories = self.db.all_memories()
        by_layer: dict[str, int] = {}
        by_kind: dict[str, int] = {}
        for memory in memories:
            by_layer[memory.layer] = by_layer.get(memory.layer, 0) + 1
            by_kind[memory.kind] = by_kind.get(memory.kind, 0) + 1
        return {
            "active": len(memories),
            "by_layer": by_layer,
            "by_kind": by_kind,
            "bytes": sum(len(m.title) + len(m.body) for m in memories),
        }

    def export(self) -> list[dict[str, Any]]:
        return [m.as_dict() for m in self.db.all_memories(include_archived=True)]

    def _decorate(self, memory: MemoryRecord, score: float) -> dict[str, Any]:
        data = memory.as_dict()
        data["score"] = round(score, 3)
        data["tokens"] = estimate_tokens(memory.title + "\n" + memory.body)
        return data


def format_memories(memories: list[dict[str, Any]], budget: int = 700) -> str:
    if not memories:
        return ""
    lines = ["## Memory"]
    used = 0
    for memory in memories:
        line = f"- [{memory['layer']}/{memory['kind']}] {memory['title']}"
        if memory.get("tags"):
            line += f"  _(tags: {memory['tags']})_"
        cost = estimate_tokens(line) + estimate_tokens(memory["body"][:500])
        if used + cost > budget:
            break
        used += cost
        lines.append(line)
        body = re.sub(r"\s+", " ", memory["body"]).strip()
        if body:
            lines.append("  " + body[:500])
    return "\n".join(lines) if len(lines) > 1 else ""
