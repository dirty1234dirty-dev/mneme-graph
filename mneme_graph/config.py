"""Configuration, language detection, and token estimation."""

from __future__ import annotations

import math
import os
from pathlib import Path

VERSION = "1.0.0"

IGNORE_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".mneme",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    ".idea",
    ".vscode",
    "dist",
    "build",
    "target",
    "vendor",
    "coverage",
    ".next",
    ".nuxt",
    ".turbo",
    ".cache",
    "Pods",
    "DerivedData",
}

IGNORE_SUFFIXES = {
    ".min.js",
    ".min.css",
    ".map",
    ".lock",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".ico",
    ".pdf",
    ".zip",
    ".gz",
    ".tar",
    ".whl",
    ".pyc",
    ".so",
    ".dll",
    ".dylib",
    ".exe",
    ".bin",
    ".woff",
    ".woff2",
    ".ttf",
    ".mp4",
    ".mov",
}

LANG_BY_SUFFIX = {
    ".py": "python",
    ".pyi": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".mts": "typescript",
    ".cts": "typescript",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".kt": "kotlin",
    ".kts": "kotlin",
    ".cs": "csharp",
    ".c": "c",
    ".h": "c",
    ".cc": "cpp",
    ".cpp": "cpp",
    ".cxx": "cpp",
    ".hpp": "cpp",
    ".rb": "ruby",
    ".php": "php",
    ".swift": "swift",
    ".lua": "lua",
    ".scala": "scala",
    ".dart": "dart",
    ".ex": "elixir",
    ".exs": "elixir",
    ".sh": "shell",
    ".bash": "shell",
}

TEXT_SUFFIXES = {
    ".md",
    ".mdx",
    ".rst",
    ".txt",
    ".toml",
    ".yaml",
    ".yml",
    ".json",
    ".jsonc",
    ".ini",
    ".cfg",
    ".html",
    ".css",
    ".scss",
    ".sql",
}

MAX_FILE_BYTES = 512 * 1024
MAX_CODE_CHARS = 16000
MAX_SNIPPET_CHARS = 1200


def estimate_tokens(text: str) -> int:
    """Approximate model tokens. English/code averages roughly four characters."""
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4))


def detect_language(path: Path | str) -> str | None:
    return LANG_BY_SUFFIX.get(Path(path).suffix.lower())


def is_indexable(path: Path) -> bool:
    name = path.name.lower()
    if any(name.endswith(ignored) for ignored in IGNORE_SUFFIXES):
        return False
    return path.suffix.lower() in LANG_BY_SUFFIX or path.suffix.lower() in TEXT_SUFFIXES


def resolve_root(explicit: str | Path | None = None) -> Path:
    """Resolve the repository root without requiring a git checkout."""
    if explicit:
        return Path(explicit).expanduser().resolve()
    env = os.environ.get("MNEME_ROOT")
    if env:
        return Path(env).expanduser().resolve()

    start = Path.cwd().resolve()
    current = start
    while True:
        if (current / ".mneme").is_dir():
            return current
        if (current / ".git").exists():
            return current
        if current.parent == current:
            return start
        current = current.parent


def db_path(root: Path) -> Path:
    return root / ".mneme" / "mneme.db"


def ensure_data_dir(root: Path) -> Path:
    data = root / ".mneme"
    data.mkdir(parents=True, exist_ok=True)
    ignore = data / ".gitignore"
    if not ignore.exists():
        ignore.write_text("*\n!.gitignore\n", encoding="utf-8")
    return data


def repo_label(root: Path) -> str:
    return root.name or str(root)


def auto_sync_enabled() -> bool:
    return os.environ.get("MNEME_AUTO_SYNC", "1").lower() not in {"0", "false", "no", "off"}
