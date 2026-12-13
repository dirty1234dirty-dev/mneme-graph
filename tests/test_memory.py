from __future__ import annotations

import time
import unittest

from mneme_graph.db import Database
from mneme_graph.memory import MemoryStore, format_memories
from tests.support import Repo


class MemoryTests(unittest.TestCase):
    def test_remember_dedupe_recall_and_forget(self) -> None:
        with Repo() as repo:
            db = Database(root=repo.root)
            db.open()
            try:
                store = MemoryStore(db, repo.root)
                memory, created = store.remember(
                    "Use WAL mode",
                    "SQLite writes use WAL so readers do not block the indexer.",
                    kind="decision",
                    tags=["sqlite", "concurrency"],
                )
                self.assertTrue(created)
                self.assertEqual(memory.layer, "L2")
                self.assertEqual(memory.kind, "decision")
                self.assertEqual(memory.tags, "sqlite,concurrency")

                duplicate, created = store.remember(
                    "Use WAL mode",
                    "SQLite writes use WAL so readers do not block the indexer.",
                    kind="decision",
                    tags=["sqlite", "durability"],
                )
                self.assertFalse(created)
                self.assertEqual(duplicate.id, memory.id)
                self.assertIn("durability", duplicate.tags)

                recalled = store.recall("sqlite concurrency", limit=3)
                self.assertEqual(recalled[0]["id"], memory.id)
                self.assertEqual(recalled[0]["layer"], "L2")
                self.assertIn("score", recalled[0])
                self.assertGreater(recalled[0]["tokens"], 0)

                store.touch([memory.id])
                touched = db.get_memory(memory.id)
                assert touched is not None
                self.assertEqual(touched.uses, 1)

                stats = store.stats()
                self.assertEqual(stats["active"], 1)
                self.assertEqual(stats["by_layer"], {"L2": 1})

                self.assertTrue(store.forget(memory.id))
                self.assertEqual(store.stats()["active"], 0)
                self.assertEqual(len(store.export()), 1)
                self.assertFalse(store.forget("mem_missing"))
            finally:
                db.close()

    def test_layer_override_and_supersede(self) -> None:
        with Repo() as repo:
            db = Database(root=repo.root)
            db.open()
            try:
                store = MemoryStore(db, repo.root)
                old, _ = store.remember("Old rule", "Use tabs for indentation.", kind="pattern")
                self.assertEqual(old.layer, "L2")
                forced, _ = store.remember("Procedure", "Ship a changelog entry.", layer="L3")
                self.assertEqual(forced.layer, "L3")

                new, created = store.remember(
                    "Replacement rule",
                    "Use spaces for indentation.",
                    kind="decision",
                    supersedes=old.id,
                )
                self.assertTrue(created)
                archived = db.get_memory(old.id)
                assert archived is not None
                self.assertEqual(archived.archived, 1)
                self.assertTrue(any(item["id"] == new.id for item in store.export()))
            finally:
                db.close()

    def test_consolidate_merges_duplicate_titles(self) -> None:
        with Repo() as repo:
            db = Database(root=repo.root)
            db.open()
            try:
                store = MemoryStore(db, repo.root)
                first, _ = store.remember(
                    "Database path", "The index lives under .mneme.", kind="fact", confidence=0.6
                )
                second, _ = store.remember(
                    "Database path", "The database file is a single SQLite file.", kind="fact", confidence=0.9
                )
                self.assertNotEqual(first.id, second.id)
                result = store.consolidate(older_than_days=0)
                self.assertEqual(result["merged"], 1)
                self.assertEqual(result["active_after"], 1)
                keeper = db.get_memory(second.id)
                assert keeper is not None
                self.assertIn("single SQLite file", keeper.body)
                self.assertIn(".mneme", keeper.body)
            finally:
                db.close()

    def test_consolidate_archives_stale_low_confidence_facts(self) -> None:
        with Repo() as repo:
            db = Database(root=repo.root)
            db.open()
            try:
                store = MemoryStore(db, repo.root)
                memory, _ = store.remember(
                    "Temporary note", "A fact nobody used.", kind="fact", confidence=0.4
                )
                db.update_memory(memory.id, updated_at=time.time() - 100 * 86400)
                result = store.consolidate(older_than_days=30)
                self.assertEqual(result["archived_stale"], 1)
                archived = db.get_memory(memory.id)
                assert archived is not None
                self.assertEqual(archived.archived, 1)
            finally:
                db.close()

    def test_remember_validation_and_format_budget(self) -> None:
        with Repo() as repo:
            db = Database(root=repo.root)
            db.open()
            try:
                store = MemoryStore(db, repo.root)
                with self.assertRaises(ValueError):
                    store.remember("", "")
                with self.assertRaises(ValueError):
                    store.remember("Bad layer", "body", layer="L9")

                memory, _ = store.remember("Short fact", "Body text for recall.", kind="fact")
                store.touch([memory.id])
                recalled = store.recall("short fact")
                self.assertEqual(format_memories(recalled, budget=500), format_memories(recalled, budget=500))
                self.assertIn("Short fact", format_memories(recalled, budget=500))
            finally:
                db.close()


if __name__ == "__main__":
    unittest.main()
