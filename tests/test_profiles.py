from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import combinations
import threading
import unittest
from unittest.mock import patch
from profiles import analyse, Memory, FIELDS, LIMIT, inspect_text


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.db = Memory()
        self.raw = b"One fox. Two ears."
        self.key = sha256(self.raw).hexdigest()

    def send(self, raw=None, name="first.txt", show=FIELDS):
        return analyse(self.db, name, self.raw if raw is None else raw, show)

    def test_all_modes(self):
        for size in [1, 2, 3]:
            for group in combinations(FIELDS, size):
                self.assertEqual(set(self.send(show=group)["measures"]), set(group))
        self.assertEqual(self.db.pending(), [self.key])

    def test_rename(self):
        a = self.send(show=["terms"])
        b = self.send(name="other.txt", show=["rhythm"])
        self.assertEqual((a["status"], b["status"]), ("new", "cached"))
        self.assertEqual(a["sha256"], b["sha256"])
        self.assertEqual(self.db.find(self.key).record["title"], "first.txt")
        self.assertEqual(b["name"], "other.txt")
        self.assertTrue(self.db.find(self.key).record["stamp"])

    def test_changed_bytes(self):
        self.send()
        self.assertEqual("new", self.send(raw=self.raw+b" ")["status"])

    def test_reject(self):
        for bad in [b"", b"\x00", b" ", b"\xff", b"a"*(LIMIT+1)]:
            with self.assertRaises(ValueError):
                self.send(bad)
        for args in [{"name": "a.csv"}, {"show": []}, {"show": ["oops"]}]:
            with self.assertRaises(ValueError):
                self.send(**args)
        self.assertEqual(self.db.rows, {})

    def test_busy_and_stale(self):
        old = self.db.claim(self.key, None, {"until": 100})
        self.assertIsNone(analyse(self.db,"x.txt",self.raw,FIELDS,lambda: 32))
        self.assertEqual(analyse(self.db,"x.txt",self.raw,FIELDS,lambda: 101)["status"], "new")
        self.assertFalse(self.db.complete(self.key,old,{}))

    def test_simultaneous(self):
        start = threading.Barrier(12)
        def invoke(i):
            start.wait(5)
            return self.send(name=str(i)+".txt")
        with patch("profiles.inspect_text", wraps=inspect_text) as parser:
            with ThreadPoolExecutor(12) as pool:
                items = list(pool.map(invoke, range(12)))
            self.assertEqual(parser.call_count, 1)
            self.assertEqual(sum(bool(r and r["status"]=="new") for r in items), 1)
            self.assertEqual(self.send()["status"], "cached")
            self.assertEqual(parser.call_count, 1)
