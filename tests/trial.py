"""Measure observed HTTPS latency on a disposable set of synthetic readings."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from secrets import token_hex
from statistics import median
import sys
from time import perf_counter
import requests

LINE = b"One night a moth woke. She saw her own shadow reflected in the water. "
FIELDS = ["terms", "openings", "rhythm"]


def send(session, pair, expected):
    title, data = pair
    start = perf_counter()
    response = session.post(base + "/inspect", files={"story": (title, data, "text/plain")},
                            data={"show": FIELDS}, timeout=90)
    elapsed = round((perf_counter() - start) * 1000, 2)
    response.raise_for_status()
    result = response.json()
    assert result["status"] == expected and sorted(result["measures"]) == sorted(FIELDS)
    return {"ms": elapsed, "sha256": result["sha256"], "status": expected}


def sample():
    return LINE * 2100 + token_hex(8).encode() + b"."


def run():
    sessions = [requests.Session() for _ in range(4)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        def warm(session):
            session.get(base + "/health", timeout=60).raise_for_status()
        list(pool.map(warm, sessions))
        send(sessions[0], ("warm.txt", sample()), "new")
        results = []
        for trial in range(6):
            data = sample()
            first = send(sessions[0], ("first.txt", data), "new")
            again = send(sessions[0], ("other.txt", data), "cached")
            assert again["sha256"] == first["sha256"]
            row = {"new": first["ms"], "hit": again["ms"], "same_digest": first["sha256"]}
            for mode in (["serial", "four"] if trial % 2 == 0 else ["four", "serial"]):
                jobs = [(sessions[i], (f"file{i}.txt", sample()), "new") for i in range(4)]
                start = perf_counter()
                if mode == "serial":
                    timings = [send(*job) for job in jobs]
                else:
                    futures = [pool.submit(send, *job) for job in jobs]
                    timings = [f.result() for f in futures]
                row[mode] = round((perf_counter() - start) * 1000, 2)
                row[mode + "_calls"] = timings
            results.append(row)
    for session in sessions:
        session.close()
    return {"finished": datetime.now(timezone.utc).isoformat(), "url": base,
            "bytes_each": len(data), "trials": results,
            "median_ms": {k: median(r[k] for r in results) for k in ("new","hit","serial","four")}}


if __name__ == "__main__":
    base = sys.argv[1].rstrip("/")
    print(json.dumps(run(), indent=2))
