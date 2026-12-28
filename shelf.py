"""Publish incremental facts in one versioned analytical database."""
from contextlib import contextmanager
from pathlib import Path
import gzip
import json
import tempfile
import zlib
from datetime import datetime, timezone
from profiles import utc

SCHEMA, *QUERIES = Path(__file__).with_suffix(".sql").read_text().split("-- report")


@contextmanager
def warehouse(file, snapshot):
    import duckdb
    if "data" in snapshot.record:
        file.write_bytes(gzip.decompress(snapshot.record["data"]))
    with duckdb.connect(str(file), config={"threads": 1, "memory_limit": "128MB"}) as con:
        con.execute("SET TimeZone='UTC'")
        if not snapshot.record:
            con.execute(SCHEMA)
        yield con


def query(con, sql):
    result = con.execute(sql)
    names = [field[0] for field in result.description]
    return [dict(zip(names, row)) for row in result.fetchall()]


def dashboard(store):
    with tempfile.TemporaryDirectory() as tmp:
        with warehouse(Path(tmp)/"read.db", store.snapshot()) as con:
            totals, bands, openings, runs = [query(con, sql) for sql in QUERIES]
    for row in runs:
        row["published"] = row["published"].isoformat(timespec="milliseconds")
    return dict(totals=totals[0], bands=bands, openings=openings, runs=runs)


def append(con, key, record):
    p = json.loads(zlib.decompress(record["profile"]))
    con.execute("INSERT INTO story VALUES (?,?,?,?,?)",
                [key, record["stamp"], p["words"], p["sentences"], p["rhythm"]["longest"][1]])
    rows = [(key, kind, word, hits) for kind in ["openings", "terms"]
            for word, hits in p[kind]]
    con.executemany("INSERT INTO vocabulary VALUES (?,?,?,?)", rows)
    con.executemany("INSERT INTO lengths VALUES (?,?,?)",
                    [(key, n, count) for n, count in p["rhythm"]["histogram"]])


def publish(store, source, min_gap=10):
    for _ in range(3):
        old = store.snapshot()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"write.db"
            with warehouse(path, old) as con:
                recent = con.execute("SELECT max(published) FROM publication").fetchone()[0]
                if source == "manual" and recent:
                    elapsed = (datetime.now(timezone.utc)-recent).total_seconds()
                    if elapsed < min_gap:
                        raise BlockingIOError("Wait ten seconds between updates.")
                keys = store.pending()
                con.execute("BEGIN TRANSACTION")
                added = 0
                for k in keys:
                    if not con.execute("SELECT 1 FROM story WHERE digest=?", [k]).fetchone():
                        append(con, k, store.find(k).record)
                        added += 1
                total = con.execute("SELECT count(*) FROM story").fetchone()[0]
                stamp = utc()
                con.execute("INSERT INTO publication VALUES (?,?,?,?)",
                            [stamp, source, added, total])
                con.execute("COMMIT")
                con.execute("CHECKPOINT")
            packed = gzip.compress(path.read_bytes(), compresslevel=3)
            if store.swap(old.version, packed):
                store.acknowledge(keys)
                return dict(published=stamp, added=added, total=total, origin=source)
    raise RuntimeError("Publication conflict. Please try again.")
