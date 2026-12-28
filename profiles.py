"""Content-addressed story profiles and a small in-process test store."""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import re
from threading import RLock
import time
import zlib

from reading import inspect_text

FIELDS = ("rhythm", "terms", "openings")
LIMIT = 192 * 1024


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


@dataclass(frozen=True)
class Item:
    version: object
    record: dict


def analyse(db, name, data, fields, clock=time.time):
    if not fields or set(fields) - set(FIELDS):
        raise ValueError("Select rhythm, terms or opening words.")
    if not name.lower().endswith(".txt") or not 0 < len(data) <= LIMIT:
        raise ValueError("Use a non-empty .txt file of at most 192 KiB.")
    if b"\0" in data:
        raise ValueError("This file contains binary data.")
    name = re.split(r"[\\/]", name)[-1][-96:]
    key = hashlib.sha256(data).hexdigest()
    row = db.find(key)
    if row and "profile" in row.record:
        mode = "cached"
        packed = row.record["profile"]
    else:
        now = clock()
        if row and row.record["until"] > now:
            return None
        claim = db.claim(key, row, {"title": name, "until": now + 90})
        if claim is None:
            return None
        try:
            values = inspect_text(data)
            if not values["words"]:
                raise ValueError("Add at least one word to the story.")
            packed = zlib.compress(json.dumps(values, ensure_ascii=False).encode())
            if len(packed) > 64000:
                raise ValueError("The profile is too large. Split this story.")
        except ValueError:
            db.cancel(key, claim)
            raise
        if not db.complete(key, claim, {"title": name, "stamp": utc(), "profile": packed}):
            return None
        mode = "new"
    result = json.loads(zlib.decompress(packed))
    return {"name": name, "status": mode, "sha256": key, "words": result["words"],
            "sentences": result["sentences"],
            "measures": {k: result[k] for k in fields}}


class Memory:
    """Match the conditional-write and pending-transfer contract locally."""
    def __init__(self):
        self.lock = RLock()
        self.rows = {}
        self.outbox = set()
        self.edition = Item(0, {})
        self.version = 0

    def find(self, key):
        with self.lock:
            return self.rows.get(key)

    def claim(self, key, expected, record):
        with self.lock:
            if self.rows.get(key) != expected:
                return None
            self.version += 1
            self.rows[key] = Item(self.version, record)
            return self.rows[key]

    def cancel(self, key, expected):
        with self.lock:
            if self.rows.get(key) == expected:
                del self.rows[key]

    def complete(self, key, expected, record):
        with self.lock:
            if self.claim(key, expected, record) is None:
                return False
            self.outbox.add(key)
            return True

    def pending(self):
        with self.lock:
            return sorted(self.outbox)

    def acknowledge(self, keys):
        with self.lock:
            self.outbox.difference_update(keys)

    def snapshot(self):
        with self.lock:
            return self.edition

    def swap(self, version, payload):
        with self.lock:
            if self.edition.version != version:
                return False
            self.edition = Item(version+1, {"data": payload})
            return True
