from __future__ import annotations

import unittest

from mneme_graph.db import Database
from mneme_graph.graph import Indexer
from mneme_graph.memory import MemoryStore
from tests.support import Repo

ROUTER = '''def route_context(task, budget=1200):
    """Rank symbols and memories for a task."""
    return [task, budget]


def route_memory(task):
    return route_context(task)
'''


class PackTests(unittest.TestCase):
    def test_pack_respects_budget_and_includes_memory(self) -> None:
        with Repo() as repo:
            repo.write("router.py", ROUTER)
            db = Database(root=repo.root)
            db.open()
            try:
                indexer = Indexer(repo.root, db=db, auto_sync=False)
                indexer.sync()
                memory = MemoryStore(db, repo.root)
                memory.remember(
                    "Context packs reserve memory",
                    "Roughly a quarter of the token budget is reserved for layered memory.",
                    kind="decision",
                    tags=["context", "budget"],
                )
                result = indexer.pack("route context budget memory", budget=420)
                self.assertEqual(result.budget, 420)
                self.assertIn("route_context", result.text)
                self.assertIn("## Memory", result.text)
                self.assertIn("Context packs reserve memory", result.text)
                self.assertTrue(result.memories)
                self.assertLessEqual(result.tokens, result.budget)

                large = indexer.pack("route context budget memory", budget=1200)
                self.assertLessEqual(large.tokens, large.budget)
                self.assertIn("route_context", large.text)

                no_memory = indexer.pack("route context", budget=300, include_memory=False)
                self.assertNotIn("## Memory", no_memory.text)
                self.assertFalse(no_memory.memories)
                self.assertIn("route_context", no_memory.text)

                clamped = indexer.pack("route", budget=50)
                self.assertEqual(clamped.budget, 200)
            finally:
                db.close()

    def test_pack_on_empty_repo_explains_next_step(self) -> None:
        with Repo() as repo:
            db = Database(root=repo.root)
            db.open()
            try:
                indexer = Indexer(repo.root, db=db, auto_sync=False)
                indexer.sync()
                result = indexer.pack("anything at all", budget=200)
                self.assertIn("No indexed symbols matched", result.text)
                self.assertEqual(result.symbols, [])
            finally:
                db.close()

    def test_pack_links_callers(self) -> None:
        with Repo() as repo:
            repo.write("chain.py", "def leaf():\n    return 1\n\ndef caller():\n    return leaf()\n")
            db = Database(root=repo.root)
            db.open()
            try:
                indexer = Indexer(repo.root, db=db, auto_sync=False)
                indexer.sync()
                result = indexer.pack("leaf caller", budget=500)
                self.assertTrue(result.symbols)
                self.assertIn("Graph links", result.text)
                self.assertIn("caller", result.text)
            finally:
                db.close()


if __name__ == "__main__":
    unittest.main()
