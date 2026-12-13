from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

from tests.support import Repo

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MCP_SCRIPT = PROJECT_ROOT / "scripts" / "mneme_mcp.py"


class MCPTests(unittest.TestCase):
    def test_stdio_handshake_tools_and_memory(self) -> None:
        with Repo() as repo:
            repo.write("router.py", "def route_context(task):\n    return task\n")
            requests = [
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {},
                        "clientInfo": {"name": "unit-test", "version": "1.0"},
                    },
                },
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {"name": "mneme_index", "arguments": {}},
                },
                {
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {"name": "mneme_pack", "arguments": {"task": "route context", "budget": 300}},
                },
                {
                    "jsonrpc": "2.0",
                    "id": 5,
                    "method": "tools/call",
                    "params": {
                        "name": "mneme_remember",
                        "arguments": {
                            "title": "MCP memory",
                            "body": "MCP remember tool persists project facts.",
                            "kind": "fact",
                        },
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 6,
                    "method": "tools/call",
                    "params": {"name": "mneme_recall", "arguments": {"query": "MCP remember"}},
                },
                {
                    "jsonrpc": "2.0",
                    "id": 7,
                    "method": "tools/call",
                    "params": {"name": "mneme_status", "arguments": {}},
                },
                {"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "missing", "arguments": {}}},
                {"jsonrpc": "2.0", "id": 9, "method": "ping", "params": {}},
            ]
            payload = "\n".join(json.dumps(item) for item in requests) + "\n"
            proc = subprocess.run(
                [sys.executable, str(MCP_SCRIPT), "--root", str(repo.root), "--no-auto-sync"],
                input=payload,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=90,
                cwd=str(PROJECT_ROOT),
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            responses = {}
            for line in proc.stdout.splitlines():
                if line.strip():
                    message = json.loads(line)
                    responses[message.get("id")] = message
            self.assertEqual(set(responses), {1, 2, 3, 4, 5, 6, 7, 8, 9})

            init = responses[1]["result"]
            self.assertEqual(init["protocolVersion"], "2024-11-05")
            self.assertEqual(init["serverInfo"]["name"], "mneme-graph")
            self.assertIn("tools", init["capabilities"])

            tools = responses[2]["result"]["tools"]
            names = {tool["name"] for tool in tools}
            self.assertEqual(
                names,
                {
                    "mneme_pack",
                    "mneme_search",
                    "mneme_impact",
                    "mneme_remember",
                    "mneme_recall",
                    "mneme_status",
                    "mneme_index",
                    "mneme_consolidate",
                    "mneme_forget",
                },
            )
            self.assertTrue(all("inputSchema" in tool for tool in tools))

            index = responses[3]["result"]
            self.assertFalse(index["isError"])
            self.assertGreaterEqual(index["structuredContent"]["counts"]["files"], 1)

            pack = responses[4]["result"]
            self.assertFalse(pack["isError"])
            self.assertIn("route_context", pack["content"][0]["text"])
            self.assertEqual(pack["structuredContent"]["budget"], 300)

            remember = responses[5]["result"]
            self.assertFalse(remember["isError"])
            self.assertIn("created", remember["content"][0]["text"])
            recall = responses[6]["result"]
            self.assertIn("MCP memory", recall["content"][0]["text"])

            status = json.loads(responses[7]["result"]["content"][0]["text"])
            self.assertGreaterEqual(status["memory"]["active"], 1)

            self.assertTrue(responses[8]["result"]["isError"])
            self.assertEqual(responses[9]["result"], {})


if __name__ == "__main__":
    unittest.main()
