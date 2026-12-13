from __future__ import annotations

import unittest

from mneme_graph.db import Database
from mneme_graph.graph import Indexer
from tests.support import Repo

CORE = '''def helper(value):
    return value.strip()


def extra(value):
    return helper(value)
'''

APP = '''from pkg.core import helper


def run():
    return helper("x")
'''


class IndexTests(unittest.TestCase):
    def test_sync_search_impact_and_incremental(self) -> None:
        with Repo() as repo:
            repo.write("pkg/__init__.py", "")
            repo.write("pkg/core.py", CORE)
            repo.write("app.py", APP)
            db = Database(root=repo.root)
            db.open()
            try:
                indexer = Indexer(repo.root, db=db, auto_sync=False)
                result = indexer.sync()
                self.assertEqual(result["scanned"], 3)
                self.assertEqual(result["indexed"], 3)
                self.assertEqual(result["removed"], 0)
                self.assertEqual(result["errors"], [])
                counts = result["counts"]
                self.assertEqual(counts["files"], 3)
                self.assertEqual(counts["symbols"], 3)
                self.assertEqual(counts["call_edges"], 2)
                self.assertEqual(counts["import_edges"], 1)
                self.assertGreaterEqual(result["resolved_edges"], 2)

                hits = indexer.search("helper")
                self.assertTrue(hits)
                self.assertEqual(hits[0]["name"], "helper")
                self.assertIn("core.py", hits[0]["file_path"])

                impact = indexer.impact("helper")
                self.assertIsNotNone(impact)
                assert impact is not None
                callers = {item["qualname"] for item in impact["callers"]}
                self.assertTrue({"extra", "run"} <= callers)
                self.assertEqual(impact["affected_files"], ["app.py", "pkg/core.py"])
                self.assertIsNone(indexer.impact("does_not_exist"))

                again = indexer.sync()
                self.assertEqual(again["indexed"], 0)
                self.assertEqual(again["unchanged"], 3)

                repo.write("pkg/core.py", CORE + "\n\ndef third(value):\n    return extra(value)\n")
                changed = indexer.sync()
                self.assertEqual(changed["indexed"], 1)
                self.assertEqual(changed["unchanged"], 2)
                self.assertTrue(indexer.search("third"))

                repo.remove("app.py")
                removed = indexer.sync()
                self.assertEqual(removed["removed"], 1)
                self.assertEqual(removed["counts"]["files"], 2)
                self.assertIsNone(indexer.symbol("run"))
            finally:
                db.close()

    def test_auto_sync_picks_up_new_files(self) -> None:
        with Repo() as repo:
            repo.write("base.py", "def base():\n    return 1\n")
            db = Database(root=repo.root)
            db.open()
            try:
                indexer = Indexer(repo.root, db=db, auto_sync=True)
                indexer.sync()
                repo.write("later.py", "def later():\n    return 2\n")
                indexer._last_check = 0.0
                hits = indexer.search("later")
                self.assertTrue(hits)
                self.assertEqual(hits[0]["name"], "later")
            finally:
                db.close()

    def test_force_reindexes_unchanged_files(self) -> None:
        with Repo() as repo:
            repo.write("one.py", "def one():\n    return 1\n")
            db = Database(root=repo.root)
            db.open()
            try:
                indexer = Indexer(repo.root, db=db, auto_sync=False)
                indexer.sync()
                forced = indexer.sync(force=True)
                self.assertEqual(forced["indexed"], 1)
                self.assertEqual(forced["unchanged"], 0)
            finally:
                db.close()


if __name__ == "__main__":
    unittest.main()
