import json

from strelton.memory import (
    MemoryMonitor,
    MemoryMonitorError,
    read_cgroup_limit,
    read_rss,
)


def main() -> int:
    checks: dict[str, bool] = {}
    monitor = MemoryMonitor(limit=3, memory_limit=1000)
    monitor.sample(rss_bytes=100, at=1.0)
    monitor.sample(rss_bytes=200, at=2.0)
    monitor.sample(rss_bytes=900, at=3.0)
    growth = monitor.growth()
    prediction = monitor.predict_oom(limit_bytes=1000)
    checks["growth"] = (
        growth == {"samples": 3, "growth_bytes": 800, "growth_rate": 400.0}
    )
    checks["high"] = (
        prediction["risk"] == "high"
        and prediction["usage_ratio"] == 0.9
        and prediction["seconds_to_limit"] == 0.25
    )
    snapshot = monitor.snapshot(event="error")
    checks["snapshot"] = (
        snapshot["event"] == "error"
        and snapshot["latest"]["rss_bytes"] == 900
        and snapshot["samples"] == 3
        and snapshot["oom"]["risk"] == "high"
    )
    monitor.sample(rss_bytes=1000, at=4.0)
    latest = monitor.latest()
    checks["limit"] = (
        len(monitor.samples()) == 3
        and latest is not None
        and latest.rss_bytes == 1000
    )
    medium = MemoryMonitor(memory_limit=1000)
    medium.sample(rss_bytes=750, at=1.0)
    checks["medium"] = medium.predict_oom()["risk"] == "medium"
    low = MemoryMonitor(memory_limit=1000)
    low.sample(rss_bytes=100, at=1.0)
    checks["low"] = low.predict_oom()["risk"] == "low"
    checks["unknown"] = MemoryMonitor().predict_oom()["risk"] == "unknown"
    checks["rss"] = read_rss() >= 0
    checks["cgroup"] = (
        MemoryMonitor(detect_limit=True).memory_limit == read_cgroup_limit()
    )
    checks["clear"] = monitor.clear() is None and monitor.latest() is None
    checks["invalid"] = all(
        (
            _raises(lambda: MemoryMonitor(limit=0)),
            _raises(lambda: MemoryMonitor(memory_limit=0)),
            _raises(lambda: MemoryMonitor().sample(rss_bytes=-1, at=1.0)),
        )
    )
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _raises(function) -> bool:
    try:
        function()
    except MemoryMonitorError:
        return True
    return False


if __name__ == "__main__":
    raise SystemExit(main())
