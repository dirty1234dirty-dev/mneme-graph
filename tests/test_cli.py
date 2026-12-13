from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

from tests.support import Repo

from mneme_graph.config import VERSION

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def run_cli(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "mneme_graph", "--root", str(root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=90,
        cwd=str(PROJECT_ROOT),
    )


class CLITests(unittest.TestCase):
    def test_end_to_end_commands(self) -> None:
        with Repo() as repo:
            repo.write("app.py", "def helper(value):\n    return value\n\ndef run():\n    return helper(1)\n")

            result = run_cli(repo.root, "index", "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            indexed = json.loads(result.stdout)
            self.assertEqual(indexed["counts"]["files"], 1)
            self.assertGreaterEqual(indexed["counts"]["symbols"], 2)

            result = run_cli(repo.root, "search", "helper", "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            hits = json.loads(result.stdout)
            self.assertEqual(hits[0]["name"], "helper")

            result = run_cli(repo.root, "impact", "helper", "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            impact = json.loads(result.stdout)
            self.assertIn("run", {item["qualname"] for item in impact["callers"]})

            result = run_cli(repo.root, "pack", "helper", "--budget", "300", "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            packed = json.loads(result.stdout)
            self.assertIn("helper", packed["text"])
            self.assertEqual(packed["budget"], 300)

            result = run_cli(
                repo.root,
                "remember",
                "--title",
                "CLI memory",
                "--body",
                "The CLI remembers project decisions.",
                "--kind",
                "decision",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("created", result.stdout)

            result = run_cli(repo.root, "recall", "CLI memory")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("CLI memory", result.stdout)

            result = run_cli(repo.root, "status", "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            status = json.loads(result.stdout)
            self.assertEqual(status["memory"]["active"], 1)
            self.assertTrue(status["fts"])

            result = run_cli(repo.root, "doctor", "--json")
            self.assertEqual(result.returncode, 0, result.stderr)
            doctor = json.loads(result.stdout)
            self.assertIn("clients", doctor)
            self.assertEqual(doctor["package"], str(PROJECT_ROOT))

    def test_exit_codes_and_version(self) -> None:
        with Repo() as repo:
            repo.write("app.py", "def only():\n    return 1\n")
            result = run_cli(repo.root, "impact", "missing")
            self.assertEqual(result.returncode, 2)
            result = run_cli(repo.root, "forget", "mem_missing")
            self.assertEqual(result.returncode, 2)
            result = run_cli(repo.root, "--version")
            self.assertEqual(result.returncode, 0)
            self.assertIn(VERSION, result.stdout)

    def test_install_dry_run(self) -> None:
        with Repo() as repo:
            config = repo.root / "settings.json"
            result = run_cli(
                repo.root,
                "install",
                "--target",
                "qoder",
                "--path",
                str(config),
                "--dry-run",
                "--json",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            payload = json.loads(result.stdout)
            self.assertTrue(payload["dry_run"])
            self.assertFalse(config.exists())


if __name__ == "__main__":
    unittest.main()
