"""Small data objects shared by the parser, index, packer, and MCP server."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class FileRecord:
    path: str
    lang: str
    size: int
    mtime: float
    sha256: str
    indexed_at: float


@dataclass
class ParsedSymbol:
    name: str
    qualname: str
    kind: str
    start_line: int
    end_line: int
    signature: str
    doc: str
    code: str
    is_public: bool = True

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ParsedImport:
    target: str
    line: int


@dataclass
class ParsedCall:
    source_qualname: str
    target: str
    line: int


@dataclass
class ParsedFile:
    path: str
    lang: str
    symbols: list[ParsedSymbol] = field(default_factory=list)
    imports: list[ParsedImport] = field(default_factory=list)
    calls: list[ParsedCall] = field(default_factory=list)


@dataclass
class MemoryRecord:
    id: str
    layer: str
    kind: str
    title: str
    body: str
    tags: str
    confidence: float
    source: str
    repo: str
    created_at: float
    updated_at: float
    last_used: float
    uses: int
    archived: int
    hash: str
    supersedes: str = ""

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class PackResult:
    text: str
    tokens: int
    budget: int
    repo: str
    symbols: list[dict[str, Any]] = field(default_factory=list)
    memories: list[dict[str, Any]] = field(default_factory=list)
    truncated: bool = False

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)
