#!/usr/bin/env python3
"""Bounded CPU load generator for internal idle-policy validation."""

import argparse
import json
import os
import signal
import time
from multiprocessing import Event, Process

MAX_DURATION_SECONDS = 1800
MAX_WORKERS = 8
UPDATE_INTERVAL_SECONDS = 2.0
CYCLE_SECONDS = 0.1


def write_state(path, value):
    directory = os.path.dirname(path)
    if directory and not os.path.isdir(directory):
        os.makedirs(directory)
    temporary = path + ".tmp"
    with open(temporary, "w") as stream:
        json.dump(value, stream, separators=(",", ":"), sort_keys=True)
    os.rename(temporary, path)


def burn(stop_event, busy_seconds):
    while not stop_event.is_set():
        start = time.time()
        while time.time() - start < busy_seconds:
            pass
        remaining = CYCLE_SECONDS - busy_seconds
        if remaining > 0:
            stop_event.wait(remaining)


def burn_cycle(stop_event, busy_seconds):
    start = time.time()
    while not stop_event.is_set() and time.time() - start < busy_seconds:
        pass
    remaining = CYCLE_SECONDS - busy_seconds
    if remaining > 0:
        stop_event.wait(remaining)


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--target-percent", type=float, required=True,
                        help="CPU percentage per worker")
    parser.add_argument("--duration-sec", type=int, required=True)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--state-path", required=True)
    args = parser.parse_args()
    if not args.run_id.replace("-", "").replace("_", "").isalnum():
        parser.error("run-id must contain only letters, numbers, hyphens, and underscores")
    if not 0 < args.target_percent <= 95:
        parser.error("target-percent must be in (0, 95]")
    if not 1 <= args.duration_sec <= MAX_DURATION_SECONDS:
        parser.error("duration-sec is outside the allowed range")
    if not 0 <= args.workers <= MAX_WORKERS:
        parser.error("workers is outside the allowed range")
    return args


def main():
    args = parse_args()
    stop_event = Event()

    def stop(signum, frame):
        del signum, frame
        stop_event.set()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    busy_seconds = CYCLE_SECONDS * (args.target_percent / 100.0)
    workers = [Process(target=burn, args=(stop_event, busy_seconds)) for _ in range(args.workers)]
    started = time.time()
    for worker in workers:
        worker.start()
    try:
        next_update = 0.0
        while not stop_event.is_set() and time.time() - started < args.duration_sec:
            now = time.time()
            if now >= next_update:
                write_state(args.state_path, {
                    "runId": args.run_id,
                    "pid": os.getpid(),
                    "workerPids": [worker.pid for worker in workers],
                    "targetPercent": args.target_percent,
                    "aggregateTargetPercent": args.target_percent * max(1, args.workers),
                    "workers": args.workers,
                    "startedAt": started,
                    "updatedAt": now,
                    "status": "running",
                })
                next_update = now + UPDATE_INTERVAL_SECONDS
            if workers:
                stop_event.wait(min(0.1, max(0, next_update - time.time())))
            else:
                burn_cycle(stop_event, busy_seconds)
    finally:
        stop_event.set()
        for worker in workers:
            worker.join(5)
            if worker.is_alive():
                worker.terminate()
                worker.join(2)
        write_state(args.state_path, {
            "runId": args.run_id,
            "pid": os.getpid(),
            "workerPids": [worker.pid for worker in workers],
            "aggregateTargetPercent": args.target_percent * max(1, args.workers),
            "workers": args.workers,
            "status": "stopped",
            "updatedAt": time.time(),
        })


if __name__ == "__main__":
    main()
