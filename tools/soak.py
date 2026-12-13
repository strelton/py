from __future__ import annotations

import argparse
import gc
import json
import threading
import time
import tracemalloc
from typing import Any

import strelton


def _dsn() -> str:
    return f"strelton://bra_test_{'a' * 24}@127.0.0.1:9/soak"


def run(
    seconds: float,
    interval: float,
    max_growth_mb: float,
    max_threads: int,
) -> dict[str, Any]:
    events = 0

    def handler(_event: dict[str, Any]) -> None:
        nonlocal events
        events += 1

    initialized = strelton.init(_dsn(), dry_run=True, handler=handler)
    for _ in range(20):
        strelton.capture_message("soak warmup")
    gc.collect()
    tracemalloc.start()
    baseline = tracemalloc.get_traced_memory()[0]
    baseline_threads = threading.active_count()
    peak_threads = baseline_threads
    started = time.monotonic()
    while time.monotonic() - started < seconds:
        strelton.capture_message("soak")
        peak_threads = max(peak_threads, threading.active_count())
        time.sleep(interval)
    gc.collect()
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    growth_mb = (current - baseline) / (1024 * 1024)
    passed = (
        initialized
        and events > 0
        and growth_mb <= max_growth_mb
        and peak_threads <= max_threads
    )
    return {
        "passed": passed,
        "initialized": initialized,
        "events": events,
        "seconds": seconds,
        "growth_mb": round(growth_mb, 3),
        "peak_bytes": peak,
        "baseline_threads": baseline_threads,
        "peak_threads": peak_threads,
        "max_growth_mb": max_growth_mb,
        "max_threads": max_threads,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="strelton-soak")
    parser.add_argument("--seconds", type=float, default=5.0)
    parser.add_argument("--interval", type=float, default=0.01)
    parser.add_argument("--max-growth-mb", type=float, default=8.0)
    parser.add_argument("--max-threads", type=int, default=8)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    result = run(
        args.seconds,
        args.interval,
        args.max_growth_mb,
        args.max_threads,
    )
    if args.json:
        print(json.dumps(result, sort_keys=True))
    else:
        print(
            f"soak {'passed' if result['passed'] else 'failed'}: "
            f"{result['events']} events, {result['growth_mb']} MiB growth, "
            f"{result['peak_threads']} threads"
        )
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
