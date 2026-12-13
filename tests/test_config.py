from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest import mock

from mneme_graph.config import (
    db_path,
    detect_language,
    ensure_data_dir,
    estimate_tokens,
    is_indexable,
    resolve_root,
)
from tests.support import Repo


class ConfigTests(unittest.TestCase):
    def test_estimate_tokens(self) -> None:
        self.assertEqual(estimate_tokens(""), 0)
        self.assertEqual(estimate_tokens("abcd"), 1)
        self.assertEqual(estimate_tokens("abcde"), 2)

    def test_language_detection_and_ignore_rules(self) -> None:
        self.assertEqual(detect_language(Path("App.TSX")), "typescript")
        self.assertEqual(detect_language(Path("worker.go")), "go")
        self.assertIsNone(detect_language(Path("archive.zip")))
        self.assertTrue(is_indexable(Path("src/core.py")))
        self.assertFalse(is_indexable(Path("dist/app.min.js")))
        self.assertFalse(is_indexable(Path("logo.png")))

    def test_resolve_root_precedence(self) -> None:
        with Repo() as repo:
            root = repo.root
            explicit = root / "explicit"
            explicit.mkdir()
            env_root = root / "envroot"
            env_root.mkdir()
            with mock.patch.dict(os.environ, {"MNEME_ROOT": str(env_root)}, clear=False):
                self.assertEqual(resolve_root(explicit), explicit.resolve())
                self.assertEqual(resolve_root(None), env_root.resolve())
            with mock.patch.dict(os.environ, {"MNEME_ROOT": ""}, clear=False):
                self.assertEqual(resolve_root(None), Path.cwd().resolve())

    def test_resolve_root_detects_git_and_data_dir(self) -> None:
        with Repo() as repo:
            child = repo.root / "a" / "b"
            child.mkdir(parents=True)
            (repo.root / ".git").mkdir()
            previous = Path.cwd()
            try:
                os.chdir(child)
                self.assertEqual(resolve_root(None), repo.root)
            finally:
                os.chdir(previous)

    def test_data_dir_contains_gitignore(self) -> None:
        with Repo() as repo:
            data = ensure_data_dir(repo.root)
            self.assertTrue((data / ".gitignore").exists())
            self.assertEqual(db_path(repo.root), repo.root / ".mneme" / "mneme.db")


if __name__ == "__main__":
    unittest.main()
