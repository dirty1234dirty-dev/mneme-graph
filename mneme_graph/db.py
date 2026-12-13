"""SQLite storage. Standard library only, FTS5 when the interpreter provides it."""

from __future__ import annotations

import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable, Iterator

from .config import db_path
from .models import MemoryRecord, ParsedCall, ParsedImport, ParsedSymbol

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS files (
    id INTEGER PRIMARY KEY,
    path TEXT NOT NULL UNIQUE,
    lang TEXT NOT NULL,
    size INTEGER NOT NULL,
    mtime REAL NOT NULL,
    sha256 TEXT NOT NULL,
    indexed_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS symbols (
    id INTEGER PRIMARY KEY,
    file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    qualname TEXT NOT NULL,
    kind TEXT NOT NULL,
    start_line INTEGER NOT NULL,
    end_line INTEGER NOT NULL,
    signature TEXT NOT NULL DEFAULT '',
    doc TEXT NOT NULL DEFAULT '',
    code TEXT NOT NULL DEFAULT '',
    code_hash TEXT NOT NULL DEFAULT '',
    is_public INTEGER NOT NULL DEFAULT 1,
    lang TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS symbols_file ON symbols(file_id);
CREATE INDEX IF NOT EXISTS symbols_name ON symbols(name);
CREATE INDEX IF NOT EXISTS symbols_qualname ON symbols(qualname);

CREATE TABLE IF NOT EXISTS edges (
    id INTEGER PRIMARY KEY,
    src_symbol_id INTEGER REFERENCES symbols(id) ON DELETE CASCADE,
    src_file_id INTEGER REFERENCES files(id) ON DELETE CASCADE,
    dst_symbol_id INTEGER REFERENCES symbols(id) ON DELETE SET NULL,
    dst_name TEXT NOT NULL,
    kind TEXT NOT NULL,
    line INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS edges_src ON edges(src_symbol_id);
CREATE INDEX IF NOT EXISTS edges_dst ON edges(dst_symbol_id);
CREATE INDEX IF NOT EXISTS edges_file ON edges(src_file_id);
CREATE INDEX IF NOT EXISTS edges_name ON edges(dst_name);

CREATE TABLE IF NOT EXISTS memories (
    id TEXT PRIMARY KEY,
    layer TEXT NOT NULL,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    tags TEXT NOT NULL DEFAULT '',
    confidence REAL NOT NULL,
    source TEXT NOT NULL DEFAULT '',
    repo TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    last_used REAL NOT NULL,
    uses INTEGER NOT NULL DEFAULT 0,
    archived INTEGER NOT NULL DEFAULT 0,
    hash TEXT NOT NULL,
    supersedes TEXT NOT NULL DEFAULT ''
);
CREATE UNIQUE INDEX IF NOT EXISTS memories_hash ON memories(hash);
CREATE INDEX IF NOT EXISTS memories_layer ON memories(layer);
CREATE INDEX IF NOT EXISTS memories_archived ON memories(archived);
"""

FTS_SCHEMA = """
CREATE VIRTUAL TABLE IF NOT EXISTS symbols_fts USING fts5(
    name, qualname, doc, code,
    content='symbols', content_rowid='id', tokenize='unicode61'
);
CREATE TRIGGER IF NOT EXISTS symbols_ai AFTER INSERT ON symbols BEGIN
    INSERT INTO symbols_fts(rowid, name, qualname, doc, code)
    VALUES (new.id, new.name, new.qualname, new.doc, new.code);
END;
CREATE TRIGGER IF NOT EXISTS symbols_ad AFTER DELETE ON symbols BEGIN
    INSERT INTO symbols_fts(symbols_fts, rowid, name, qualname, doc, code)
    VALUES ('delete', old.id, old.name, old.qualname, old.doc, old.code);
END;
CREATE TRIGGER IF NOT EXISTS symbols_au AFTER UPDATE ON symbols BEGIN
    INSERT INTO symbols_fts(symbols_fts, rowid, name, qualname, doc, code)
    VALUES ('delete', old.id, old.name, old.qualname, old.doc, old.code);
    INSERT INTO symbols_fts(rowid, name, qualname, doc, code)
    VALUES (new.id, new.name, new.qualname, new.doc, new.code);
END;

CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(
    title, body, tags,
    content='memories', content_rowid='rowid', tokenize='unicode61'
);
"""


def _terms(query: str) -> list[str]:
    return [t for t in re.findall(r"[A-Za-z0-9_$]+", query.lower()) if len(t) > 1]


def _like_score(text: str, terms: list[str]) -> int:
    lowered = text.lower()
    return sum(1 for term in terms if term in lowered)


class Database:
    def __init__(self, path: str | Path | None = None, root: str | Path | None = None):
        if path is None:
            if root is None:
                raise ValueError("Database needs a path or a root")
            path = db_path(Path(root).resolve())
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn: sqlite3.Connection | None = None
        self.fts_enabled = False

    def __enter__(self) -> "Database":
        self.open()
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def open(self) -> sqlite3.Connection:
        if self.conn is not None:
            return self.conn
        self.conn = sqlite3.connect(str(self.path), timeout=10.0)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.executescript(SCHEMA)
        try:
            self.conn.executescript(FTS_SCHEMA)
            self.fts_enabled = True
        except sqlite3.OperationalError:
            self.fts_enabled = False
        self.conn.commit()
        return self.conn

    def close(self) -> None:
        if self.conn is not None:
            self.conn.close()
            self.conn = None

    @contextmanager
    def tx(self) -> Iterator[sqlite3.Connection]:
        conn = self.open()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise

    # ---------------------------------------------------------------- meta
    def set_meta(self, key: str, value: str) -> None:
        with self.tx() as conn:
            conn.execute(
                "INSERT INTO meta(key, value) VALUES(?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, value),
            )

    def get_meta(self, key: str, default: str = "") -> str:
        row = self.open().execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    def all_meta(self) -> dict[str, str]:
        return {r["key"]: r["value"] for r in self.open().execute("SELECT key, value FROM meta")}

    # --------------------------------------------------------------- files
    def file_rows(self) -> dict[str, sqlite3.Row]:
        rows = self.open().execute("SELECT * FROM files").fetchall()
        return {r["path"]: r for r in rows}

    def replace_file(
        self,
        path: str,
        lang: str,
        size: int,
        mtime: float,
        sha256: str,
        indexed_at: float,
        symbols: Iterable[ParsedSymbol],
        imports: Iterable[ParsedImport],
        calls: Iterable[ParsedCall],
    ) -> None:
        with self.tx() as conn:
            conn.execute("DELETE FROM files WHERE path=?", (path,))
            cur = conn.execute(
                "INSERT INTO files(path, lang, size, mtime, sha256, indexed_at) "
                "VALUES(?,?,?,?,?,?)",
                (path, lang, size, mtime, sha256, indexed_at),
            )
            file_id = int(cur.lastrowid)
            symbol_ids: dict[str, int] = {}
            for sym in symbols:
                import hashlib

                code_hash = hashlib.sha1(sym.code.encode("utf-8", "replace")).hexdigest()
                cur = conn.execute(
                    "INSERT INTO symbols(file_id, name, qualname, kind, start_line, end_line, "
                    "signature, doc, code, code_hash, is_public, lang) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        file_id,
                        sym.name,
                        sym.qualname,
                        sym.kind,
                        sym.start_line,
                        sym.end_line,
                        sym.signature,
                        sym.doc,
                        sym.code,
                        code_hash,
                        int(sym.is_public),
                        lang,
                    ),
                )
                symbol_ids.setdefault(sym.qualname, int(cur.lastrowid))

            seen: set[tuple[Any, str, str, int]] = set()
            for imp in imports:
                if not imp.target:
                    continue
                key = (None, imp.target, "import", imp.line)
                if key in seen:
                    continue
                seen.add(key)
                conn.execute(
                    "INSERT INTO edges(src_symbol_id, src_file_id, dst_name, kind, line) "
                    "VALUES(NULL,?,?,?,?)",
                    (file_id, imp.target, "import", imp.line),
                )
            for call in calls:
                src_id = symbol_ids.get(call.source_qualname)
                key = (src_id, call.target, "call", call.line)
                if key in seen or not call.target:
                    continue
                seen.add(key)
                conn.execute(
                    "INSERT INTO edges(src_symbol_id, src_file_id, dst_name, kind, line) "
                    "VALUES(?,?,?,?,?)",
                    (src_id, file_id, call.target, "call", call.line),
                )

    def delete_file(self, path: str) -> None:
        with self.tx() as conn:
            conn.execute("DELETE FROM files WHERE path=?", (path,))

    def touch_file(self, path: str, size: int, mtime: float) -> None:
        with self.tx() as conn:
            conn.execute(
                "UPDATE files SET size=?, mtime=? WHERE path=?",
                (size, mtime, path),
            )

    def resolve_call_edges(self) -> int:
        """Attach call edges to symbol ids, preferring a caller in the same file."""
        conn = self.open()
        rows = conn.execute(
            "SELECT id, src_file_id, dst_name FROM edges "
            "WHERE kind='call' AND dst_symbol_id IS NULL"
        ).fetchall()
        if not rows:
            return 0
        symbols = conn.execute("SELECT id, name, qualname, file_id FROM symbols").fetchall()
        by_name: dict[str, list[sqlite3.Row]] = {}
        by_qualname: dict[str, sqlite3.Row] = {}
        for sym in symbols:
            by_name.setdefault(sym["name"], []).append(sym)
            by_qualname.setdefault(sym["qualname"], sym)
        updated = 0
        with self.tx() as tx:
            for edge in rows:
                candidates = by_name.get(edge["dst_name"], [])
                target = None
                if candidates:
                    same_file = [c for c in candidates if c["file_id"] == edge["src_file_id"]]
                    target = (same_file or candidates)[0]
                else:
                    target = by_qualname.get(edge["dst_name"])
                if target is not None:
                    tx.execute("UPDATE edges SET dst_symbol_id=? WHERE id=?", (target["id"], edge["id"]))
                    updated += 1
        return updated

    # ------------------------------------------------------------- symbols
    def _row_to_symbol(self, row: sqlite3.Row) -> dict[str, Any]:
        data = dict(row)
        data["is_public"] = bool(data.get("is_public"))
        return data

    def all_symbols(self) -> list[sqlite3.Row]:
        return self.open().execute("SELECT id, name, qualname, file_id FROM symbols").fetchall()

    def get_symbol(self, symbol_id: int) -> dict[str, Any] | None:
        row = self.open().execute(
            "SELECT s.*, f.path AS file_path, f.lang AS file_lang FROM symbols s "
            "JOIN files f ON f.id=s.file_id WHERE s.id=?",
            (symbol_id,),
        ).fetchone()
        return self._row_to_symbol(row) if row else None

    def find_symbols(self, name: str, path: str | None = None) -> list[dict[str, Any]]:
        sql = (
            "SELECT s.*, f.path AS file_path, f.lang AS file_lang FROM symbols s "
            "JOIN files f ON f.id=s.file_id WHERE (s.name=? OR s.qualname=?)"
        )
        params: list[Any] = [name, name]
        if path:
            sql += " AND f.path=?"
            params.append(path)
        sql += " ORDER BY s.is_public DESC, s.start_line ASC"
        return [self._row_to_symbol(r) for r in self.open().execute(sql, params).fetchall()]

    def search_symbols(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        terms = _terms(query)
        if not terms:
            return []
        conn = self.open()
        rows: list[sqlite3.Row] = []
        if self.fts_enabled:
            fts_query = " OR ".join(f'"{t}"*' for t in terms)
            try:
                rows = conn.execute(
                    "SELECT s.*, f.path AS file_path, f.lang AS file_lang FROM symbols_fts "
                    "JOIN symbols s ON s.id=symbols_fts.rowid JOIN files f ON f.id=s.file_id "
                    "WHERE symbols_fts MATCH ? LIMIT ?",
                    (fts_query, max(60, limit * 8)),
                ).fetchall()
            except sqlite3.OperationalError:
                rows = []
        if not rows:
            where = " AND ".join(
                ["(LOWER(s.name) LIKE ? OR LOWER(s.qualname) LIKE ? OR LOWER(s.doc) LIKE ? OR LOWER(s.code) LIKE ? OR LOWER(f.path) LIKE ?)"]
                * len(terms)
            )
            params: list[Any] = []
            for term in terms:
                pat = f"%{term}%"
                params.extend([pat, pat, pat, pat, pat])
            rows = conn.execute(
                "SELECT s.*, f.path AS file_path, f.lang AS file_lang FROM symbols s "
                f"JOIN files f ON f.id=s.file_id WHERE {where} LIMIT ?",
                (*params, max(80, limit * 10)),
            ).fetchall()

        scored: list[tuple[float, dict[str, Any]]] = []
        for row in rows:
            data = self._row_to_symbol(row)
            score = 0.0
            name = data["name"].lower()
            qual = data["qualname"].lower()
            doc = (data["doc"] or "").lower()
            code = (data["code"] or "").lower()
            path = data["file_path"].lower()
            for term in terms:
                if name == term:
                    score += 24
                elif name.startswith(term):
                    score += 12
                elif term in name:
                    score += 8
                if qual == term:
                    score += 18
                elif term in qual:
                    score += 6
                if term in doc:
                    score += 3
                if term in path:
                    score += 2
                if term in code:
                    score += 1
            if data["is_public"]:
                score += 1.5
            if data["kind"] in {"class", "function", "method"}:
                score += 0.5
            data["score"] = round(score, 3)
            data["snippet"] = _snippet(data["code"], 220)
            scored.append((score, data))
        scored.sort(key=lambda item: (-item[0], len(item[1]["qualname"]), item[1]["file_path"]))
        return [item[1] for item in scored[:limit]]

    def callers(self, symbol_id: int) -> list[dict[str, Any]]:
        rows = self.open().execute(
            "SELECT e.line, s.*, f.path AS file_path, f.lang AS file_lang FROM edges e "
            "JOIN symbols s ON s.id=e.src_symbol_id JOIN files f ON f.id=s.file_id "
            "WHERE e.kind='call' AND e.dst_symbol_id=? ORDER BY f.path, e.line",
            (symbol_id,),
        ).fetchall()
        return [self._row_to_symbol(r) for r in rows]

    def callees(self, symbol_id: int) -> list[dict[str, Any]]:
        rows = self.open().execute(
            "SELECT e.line, e.dst_name, e.dst_symbol_id, s.*, f.path AS file_path, "
            "f.lang AS file_lang FROM edges e "
            "LEFT JOIN symbols s ON s.id=e.dst_symbol_id LEFT JOIN files f ON f.id=s.file_id "
            "WHERE e.kind='call' AND e.src_symbol_id=? ORDER BY e.line",
            (symbol_id,),
        ).fetchall()
        out = []
        for row in rows:
            data = dict(row)
            if data.get("id") is None:
                data = {
                    "id": None,
                    "name": data["dst_name"],
                    "qualname": data["dst_name"],
                    "kind": "external",
                    "file_path": "",
                    "line": data["line"],
                    "is_public": False,
                    "score": 0,
                }
            else:
                data = self._row_to_symbol(row)
                data["line"] = row["line"]
            out.append(data)
        return out

    def imports_for_file(self, file_id: int) -> list[str]:
        rows = self.open().execute(
            "SELECT DISTINCT dst_name FROM edges WHERE kind='import' AND src_file_id=?",
            (file_id,),
        ).fetchall()
        return [r["dst_name"] for r in rows]

    # ------------------------------------------------------------ memories
    def all_memories(self, include_archived: bool = False) -> list[MemoryRecord]:
        sql = "SELECT * FROM memories"
        if not include_archived:
            sql += " WHERE archived=0"
        sql += " ORDER BY updated_at DESC"
        return [MemoryRecord(**dict(r)) for r in self.open().execute(sql).fetchall()]

    def get_memory(self, memory_id: str) -> MemoryRecord | None:
        row = self.open().execute("SELECT * FROM memories WHERE id=?", (memory_id,)).fetchone()
        return MemoryRecord(**dict(row)) if row else None

    def find_memory_by_hash(self, digest: str) -> MemoryRecord | None:
        row = self.open().execute("SELECT * FROM memories WHERE hash=?", (digest,)).fetchone()
        return MemoryRecord(**dict(row)) if row else None

    def insert_memory(self, memory: MemoryRecord) -> None:
        with self.tx() as conn:
            conn.execute(
                "INSERT INTO memories(id, layer, kind, title, body, tags, confidence, source, "
                "repo, created_at, updated_at, last_used, uses, archived, hash, supersedes) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    memory.id,
                    memory.layer,
                    memory.kind,
                    memory.title,
                    memory.body,
                    memory.tags,
                    memory.confidence,
                    memory.source,
                    memory.repo,
                    memory.created_at,
                    memory.updated_at,
                    memory.last_used,
                    memory.uses,
                    memory.archived,
                    memory.hash,
                    memory.supersedes,
                ),
            )
            if self.fts_enabled:
                conn.execute(
                    "INSERT INTO memories_fts(rowid, title, body, tags) "
                    "SELECT rowid, title, body, tags FROM memories WHERE id=?",
                    (memory.id,),
                )

    def update_memory(self, memory_id: str, **fields: Any) -> None:
        allowed = {
            "layer",
            "kind",
            "title",
            "body",
            "tags",
            "confidence",
            "source",
            "updated_at",
            "last_used",
            "uses",
            "archived",
            "supersedes",
        }
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return
        assignments = ", ".join(f"{key}=?" for key in updates)
        with self.tx() as conn:
            conn.execute(
                f"UPDATE memories SET {assignments} WHERE id=?",
                (*updates.values(), memory_id),
            )
            if self.fts_enabled:
                conn.execute("INSERT INTO memories_fts(memories_fts) VALUES('rebuild')")

    def touch_memories(self, ids: Iterable[str], now: float) -> None:
        ids = list(ids)
        if not ids:
            return
        with self.tx() as conn:
            for memory_id in ids:
                conn.execute(
                    "UPDATE memories SET uses=uses+1, last_used=? WHERE id=?",
                    (now, memory_id),
                )

    # --------------------------------------------------------------- stats
    def counts(self) -> dict[str, int]:
        conn = self.open()
        def count(sql: str) -> int:
            return int(conn.execute(sql).fetchone()[0])
        return {
            "files": count("SELECT COUNT(*) FROM files"),
            "symbols": count("SELECT COUNT(*) FROM symbols"),
            "edges": count("SELECT COUNT(*) FROM edges"),
            "call_edges": count("SELECT COUNT(*) FROM edges WHERE kind='call'"),
            "import_edges": count("SELECT COUNT(*) FROM edges WHERE kind='import'"),
            "memories": count("SELECT COUNT(*) FROM memories WHERE archived=0"),
            "archived_memories": count("SELECT COUNT(*) FROM memories WHERE archived=1"),
        }

    def languages(self) -> dict[str, int]:
        return {
            r["lang"]: r["n"]
            for r in self.open().execute(
                "SELECT lang, COUNT(*) AS n FROM files GROUP BY lang ORDER BY n DESC"
            )
        }

    def size_bytes(self) -> int:
        try:
            return self.path.stat().st_size
        except OSError:
            return 0


def _snippet(code: str, limit: int) -> str:
    text = re.sub(r"\s+", " ", code or "").strip()
    return text[:limit]
