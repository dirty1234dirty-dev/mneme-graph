from __future__ import annotations

import tempfile
from pathlib import Path


class Repo:
    """Temporary directory that behaves like a small repository."""

    def __init__(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="mneme-test-")
        self.root = Path(self._tmp.name).resolve()

    def write(self, rel: str, text: str) -> Path:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        return path

    def remove(self, rel: str) -> None:
        (self.root / rel).unlink()

    def close(self) -> None:
        self._tmp.cleanup()

    def __enter__(self) -> "Repo":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()
