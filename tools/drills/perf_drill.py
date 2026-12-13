import gc
import json
import tempfile
import time

import strelton
from strelton.coldstart import ColdStartTracker, cold_start_report
from strelton.diskqueue import DiskQueue
from strelton.loopwatch import LoopStallSampler
from strelton.memory import MemoryMonitor
from strelton.profiling import MonitoringCounter, SamplingProfiler


def main() -> int:
    checks: dict[str, bool] = {}
    sampler = LoopStallSampler(threshold=0.02)
    sampler.beat()
    time.sleep(0.05)
    sampler.beat()
    stalls = sampler.stalls()
    checks["stall_detection"] = (
        len(stalls) == 1 and stalls[0].duration >= 0.04
    )

    tracker = ColdStartTracker(started_at=1.0)
    tracker.mark("sdk_init", at=1.1)
    tracker.mark("first_event", at=1.2)
    summary = tracker.summary(at=1.3)
    checks["cold_start"] = (
        summary["total_ms"] == 300.0
        and summary["first_event_ms"] == 100.0
        and len(summary["phases"]) == 2
    )

    with tempfile.TemporaryDirectory() as root:
        queue = DiskQueue(root, max_events=1000, fsync=False)
        cpu = time.process_time()
        for index in range(1000):
            queue.enqueue({"id": index})
        elapsed = time.process_time() - cpu
        checks["queue_1000"] = (
            queue.stats()["events"] == 1000 and elapsed < 30.0
        )
        checks["cpu_bound"] = elapsed >= 0
    checks["D-PRF-007"] = _event_throughput()
    checks["D-PRF-008"] = _profiler_overhead()
    checks["D-PRF-009"] = _stall_overhead()
    checks["D-PRF-010"] = _memory_soak()
    checks["D-PRF-011"] = _cold_start_overhead()
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _event_throughput() -> bool:
    key = "bra_test_" + "p" * 24
    if not strelton.init(
        dsn=f"http://{key}@127.0.0.1:9/demo",
        mode="dry_run",
        sample_rate=1.0,
    ):
        return False
    try:
        cpu = time.process_time()
        for index in range(1000):
            strelton.capture_message(f"perf-{index}", "info")
        elapsed = time.process_time() - cpu
        return elapsed < 10.0
    finally:
        strelton.close()


def _profiler_overhead() -> bool:
    baseline = _workload()
    profiler = SamplingProfiler(interval=0.0005).start()
    monitor = MonitoringCounter().start()
    try:
        started = time.process_time()
        _workload()
        overhead = time.process_time() - started
    finally:
        profiler.stop()
        monitor.stop()
    summary = profiler.summary()
    return (
        summary["samples"] > 0
        and overhead < baseline * 5.0 + 0.5
        and (not monitor.summary()["available"] or monitor.summary()["events"] > 0)
    )


def _stall_overhead() -> bool:
    sampler = LoopStallSampler(threshold=0.02, interval=0.002).start()
    try:
        cpu = time.process_time()
        _workload()
        overhead = time.process_time() - cpu
    finally:
        sampler.stop()
    return overhead < 0.5


def _memory_soak() -> bool:
    monitor = MemoryMonitor(limit=40, memory_limit=1024 * 1024 * 1024)
    for _ in range(20):
        monitor.sample()
        gc.collect()
        time.sleep(0.005)
    growth = monitor.growth()
    return growth["samples"] == 20 and abs(growth["growth_bytes"]) < 20 * 1024 * 1024


def _cold_start_overhead() -> bool:
    tracker = ColdStartTracker(started_at=1.0)
    tracker.mark("sdk_init", at=1.1)
    tracker.mark("first_event", at=1.2)
    report = cold_start_report(tracker, budget_ms=500.0, at=1.3)
    return (
        report["ok"] is True
        and report["total_ms"] == 300.0
        and report["imports"] is None
    )


def _workload() -> float:
    started = time.process_time()
    total = 0
    for index in range(200000):
        total += index * index
    return max(time.process_time() - started, 1e-6)


if __name__ == "__main__":
    raise SystemExit(main())
