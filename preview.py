"""An independent demonstration with a real interval timer and no remote accounts."""
import argparse
from threading import Event, Thread
from app import create_app
from profiles import Memory
from shelf import publish


def start_timer(store, interval):
    stop = Event()
    def tick():
        while not stop.wait(interval):
            print(publish(store,"timer"), flush=True)
    Thread(target=tick, daemon=True).start()
    return stop


if __name__ == "__main__":
    opts = argparse.ArgumentParser()
    opts.add_argument("--seconds", type=int, default=28800)
    opts.add_argument("--port", type=int, default=5146)
    args = opts.parse_args()
    if args.seconds < 5:
        opts.error("Choose an interval of at least five seconds.")
    store = Memory()
    stop = start_timer(store, args.seconds)
    try:
        create_app(store).run(host="127.0.0.1", port=args.port, threaded=True)
    finally:
        stop.set()
