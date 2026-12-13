from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.support import Repo

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENTRY = PROJECT_ROOT / "scripts" / "action_entry.py"


def parse_outputs(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    outputs: dict[str, str] = {}
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        header = lines[index]
        if "<<" not in header:
            index += 1
            continue
        name, delimiter = header.split("<<", 1)
        index += 1
        value: list[str] = []
        while index < len(lines) and lines[index] != delimiter:
            value.append(lines[index])
            index += 1
        outputs[name] = "\n".join(value)
        index += 1
    return outputs


class ActionEntryTests(unittest.TestCase):
    def run_action(self, workspace: Path, inputs: dict[str, str]) -> tuple[subprocess.CompletedProcess[str], dict[str, str], str]:
        with tempfile.TemporaryDirectory(prefix="mneme-action-") as scratch:
            out = Path(scratch) / "outputs.txt"
            summary = Path(scratch) / "summary.md"
            env = {key: value for key, value in os.environ.items() if not key.startswith("INPUT_")}
            env.update(
                {
                    "GITHUB_WORKSPACE": str(workspace),
                    "GITHUB_OUTPUT": str(out),
                    "GITHUB_STEP_SUMMARY": str(summary),
                    "PYTHONIOENCODING": "utf-8",
                }
            )
            env.update(inputs)
            result = subprocess.run(
                [sys.executable, str(ENTRY)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=120,
                cwd=str(PROJECT_ROOT),
                env=env,
            )
            outputs = parse_outputs(out) if out.exists() else {}
            summary_text = summary.read_text(encoding="utf-8") if summary.exists() else ""
            return result, outputs, summary_text

    def test_pack_writes_outputs_and_summary(self) -> None:
        with Repo() as repo:
            repo.write("app.py", "def helper(value):\n    return value\n\ndef run():\n    return helper(1)\n")
            result, outputs, summary = self.run_action(
                repo.root,
                {"INPUT_COMMAND": "pack", "INPUT_QUERY": "helper", "INPUT_BUDGET": "200"},
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(outputs["command"], "pack")
        self.assertLessEqual(int(outputs["tokens"]), 200)
        self.assertEqual(outputs["budget"], "200")
        packed = json.loads(outputs["result"])
        self.assertIn("helper", packed["text"])
        self.assertEqual(packed["budget"], 200)
        self.assertLessEqual(packed["tokens"], packed["budget"])
        self.assertIn("MnemeGraph `pack`", summary)
        self.assertIn("200 tokens", summary)

    def test_index_search_status_and_impact(self) -> None:
        with Repo() as repo:
            repo.write("app.py", "def helper(value):\n    return value\n\ndef run():\n    return helper(1)\n")

            result, outputs, _ = self.run_action(repo.root, {"INPUT_COMMAND": "index"})
            self.assertEqual(result.returncode, 0, result.stderr)
            indexed = json.loads(outputs["result"])
            self.assertEqual(indexed["counts"]["files"], 1)

            result, outputs, _ = self.run_action(
                repo.root, {"INPUT_COMMAND": "search", "INPUT_QUERY": "helper", "INPUT_LIMIT": "5"}
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            hits = json.loads(outputs["result"])
            self.assertEqual(hits[0]["name"], "helper")
            self.assertEqual(outputs["tokens"], "")

            result, outputs, summary = self.run_action(repo.root, {"INPUT_COMMAND": "status"})
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("memory", json.loads(outputs["result"]))
            self.assertIn("Graph:", summary)

            result, outputs, _ = self.run_action(
                repo.root, {"INPUT_COMMAND": "impact", "INPUT_QUERY": "helper", "INPUT_DEPTH": "2"}
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            impact = json.loads(outputs["result"])
            self.assertIn("run", {item["qualname"] for item in impact["callers"]})

    def test_validation_errors_exit_one(self) -> None:
        with Repo() as repo:
            cases = [
                ({"INPUT_COMMAND": "pack"}, "query"),
                ({"INPUT_COMMAND": "bogus"}, "command"),
                ({"INPUT_COMMAND": "pack", "INPUT_QUERY": "x", "INPUT_BUDGET": "10"}, "budget"),
                ({"INPUT_COMMAND": "pack", "INPUT_QUERY": "x", "INPUT_WORKING_DIRECTORY": ".."}, "workspace"),
            ]
            for inputs, message in cases:
                with self.subTest(message=message):
                    result, _, _ = self.run_action(repo.root, inputs)
                    self.assertEqual(result.returncode, 1)
                    self.assertIn("::error", result.stderr)
                    self.assertIn(message, result.stderr)

    def test_missing_symbol_propagates_cli_exit_code(self) -> None:
        with Repo() as repo:
            repo.write("app.py", "def only():\n    return 1\n")
            result, outputs, _ = self.run_action(
                repo.root, {"INPUT_COMMAND": "impact", "INPUT_QUERY": "missing"}
            )
        self.assertEqual(result.returncode, 2)
        self.assertEqual(outputs, {})
        self.assertIn("exited with code 2", result.stderr)


if __name__ == "__main__":
    unittest.main()
