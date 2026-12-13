from __future__ import annotations

import json
import sys
import unittest
from unittest import mock

from mneme_graph import installer
from tests.support import Repo


class InstallerTests(unittest.TestCase):
    def test_server_spec_uses_current_interpreter(self) -> None:
        with Repo() as repo:
            spec = installer.server_spec(repo.root)
            self.assertEqual(spec["command"], sys.executable)
            self.assertTrue(spec["args"][0].endswith("mneme_mcp.py"))
            self.assertIn("--root", spec["args"])
            self.assertIn(str(repo.root), spec["args"])

    def test_server_spec_falls_back_to_module_without_launcher(self) -> None:
        with Repo() as repo:
            with mock.patch.object(installer, "repo_root", return_value=repo.root):
                spec = installer.server_spec(repo.root)
            self.assertEqual(spec["command"], sys.executable)
            self.assertEqual(spec["args"][:2], ["-m", "mneme_graph.mcp_server"])
            self.assertIn("--root", spec["args"])

    def test_json_install_is_idempotent_backed_up_and_removable(self) -> None:
        with Repo() as repo:
            config = repo.write(
                "settings.json",
                json.dumps({"mcpServers": {"other": {"command": "other"}}}, indent=2) + "\n",
            )
            first = installer.install("qoder", path=config, root=repo.root)
            self.assertEqual(first["action"], "created")
            self.assertTrue(first.get("backup"))
            data = json.loads(config.read_text(encoding="utf-8"))
            self.assertEqual(set(data["mcpServers"]), {"other", "mneme-graph"})
            entry = data["mcpServers"]["mneme-graph"]
            self.assertEqual(entry["command"], sys.executable)
            self.assertIn("mneme_pack", entry["alwaysAllow"])

            second = installer.install("qoder", path=config, root=repo.root)
            self.assertEqual(second["action"], "updated")
            data = json.loads(config.read_text(encoding="utf-8"))
            self.assertEqual(list(data["mcpServers"]), ["other", "mneme-graph"])
            self.assertEqual(data["mcpServers"]["mneme-graph"], entry)

            removed = installer.uninstall("qoder", path=config)
            self.assertEqual(removed["action"], "removed")
            data = json.loads(config.read_text(encoding="utf-8"))
            self.assertEqual(set(data["mcpServers"]), {"other"})
            self.assertEqual(installer.uninstall("qoder", path=config)["action"], "not-present")

    def test_opencode_and_vscode_shapes(self) -> None:
        with Repo() as repo:
            opencode = repo.root / "opencode.json"
            result = installer.install("opencode", path=opencode)
            data = json.loads(opencode.read_text(encoding="utf-8"))
            self.assertEqual(result["action"], "created")
            self.assertEqual(data["mcp"]["mneme-graph"]["type"], "local")
            self.assertIsInstance(data["mcp"]["mneme-graph"]["command"], list)

            vscode = repo.root / "mcp.json"
            installer.install("vscode", path=vscode)
            data = json.loads(vscode.read_text(encoding="utf-8"))
            self.assertEqual(data["servers"]["mneme-graph"]["type"], "stdio")
            self.assertIsInstance(data["servers"]["mneme-graph"]["args"], list)

    def test_codex_toml_block_round_trip(self) -> None:
        with Repo() as repo:
            config = repo.write("config.toml", '[other]\nkey = "value"\n')
            first = installer.install("codex", path=config, root=repo.root)
            self.assertEqual(first["action"], "created")
            text = config.read_text(encoding="utf-8")
            self.assertEqual(text.count(installer.MARK_START), 1)
            self.assertIn("[mcp_servers.mneme-graph]", text)
            self.assertIn('[other]', text)

            second = installer.install("codex", path=config, root=repo.root)
            self.assertEqual(second["action"], "updated")
            text = config.read_text(encoding="utf-8")
            self.assertEqual(text.count(installer.MARK_START), 1)
            self.assertEqual(text.count("[mcp_servers.mneme-graph]"), 1)

            removed = installer.uninstall("codex", path=config)
            self.assertEqual(removed["action"], "removed")
            text = config.read_text(encoding="utf-8")
            self.assertNotIn(installer.MARK_START, text)
            self.assertIn("[other]", text)

    def test_dry_run_does_not_write(self) -> None:
        with Repo() as repo:
            config = repo.root / "nested" / "settings.json"
            result = installer.install("claude", path=config, dry_run=True)
            self.assertEqual(result["action"], "created")
            self.assertFalse(config.exists())
            missing = installer.uninstall("claude", path=config, dry_run=True)
            self.assertEqual(missing["action"], "not-present")


if __name__ == "__main__":
    unittest.main()
