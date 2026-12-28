import unittest
from unittest.mock import patch
from pathlib import Path
from profiles import analyse, Memory, FIELDS
from shelf import publish, dashboard


class WarehouseTests(unittest.TestCase):
    def setUp(self):
        self.db = Memory()

    def samples(self):
        for f in Path("stories").glob("*.txt"):
            analyse(self.db, f.name, f.read_bytes(), FIELDS)

    def test_empty(self):
        r = dashboard(self.db)
        self.assertEqual(r["totals"]["stories"], 0)
        self.assertIsNone(r["totals"]["mean"])

    def test_manual_and_scheduled(self):
        self.samples()
        self.assertEqual(publish(self.db, "manual")["added"], 3)
        old = dashboard(self.db)
        self.assertEqual(old["totals"], dict(stories=3, sentences=18, words=102,
                                            mean=5.67, longest=21))
        self.assertEqual(sum(r["frequency"] for r in old["bands"]), 18)
        for f in ("A.txt","B.txt"):
            analyse(self.db, f, b"Snow fell. Fox ran.", FIELDS)
        self.assertEqual(dashboard(self.db), old)
        self.assertEqual(publish(self.db, "timer")["added"], 1)
        new = dashboard(self.db)
        self.assertEqual(new["totals"]["words"], 106)
        self.assertEqual(new["runs"][0]["origin"], "timer")
        self.assertEqual(self.db.pending(), [])

    def test_recovery_after_commit(self):
        self.samples()
        with patch.object(self.db,"acknowledge", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                publish(self.db, "timer")
        self.assertEqual(len(self.db.pending()), 3)
        with patch.object(self.db, "find", side_effect=AssertionError):
            self.assertEqual(publish(self.db, "timer")["added"], 0)
        self.assertEqual(self.db.pending(), [])

    def test_optimistic_conflict(self):
        self.samples()
        with patch.object(self.db, "swap", return_value=False) as write:
            with self.assertRaises(RuntimeError):
                publish(self.db, "timer")
            self.assertEqual(write.call_count, 3)
        self.assertEqual(len(self.db.pending()), 3)
        self.assertEqual(dashboard(self.db)["totals"]["stories"], 0)

    def test_cooldown(self):
        publish(self.db, "manual")
        with self.assertRaises(BlockingIOError):
            publish(self.db, "manual")

    def test_no_cache_dependency(self):
        self.samples()
        publish(self.db, "timer")
        result = dashboard(self.db)
        self.db.rows.clear()
        self.assertEqual(result, dashboard(self.db))
