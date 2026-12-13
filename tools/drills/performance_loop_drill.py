import json
from typing import Any

from strelton.loopwatch import Stall
from strelton.n_plus_one import NPlusOneFinding
from strelton.performance_loop import (
    PerfFinding,
    PerformanceLoopError,
    detect_blocking_async,
    detect_cold_start,
    detect_leaky_worker,
    detect_memory_pressure,
    detect_missing_cache,
    detect_n_plus_one,
    detect_pool_saturation,
    detect_worker_starvation,
    explain,
    rank_findings,
)


def main() -> int:
    checks: dict[str, bool] = {}
    worker = detect_worker_starvation(
        arrival_rate=50.0,
        workers=2,
        service_time=0.05,
        queue_wait=0.2,
        endpoint="/checkout",
    )
    checks["D-LOOP-001"] = (
        worker is not None
        and worker.kind == "worker_starvation"
        and "raise workers" in worker.proposal
        and worker.evidence["utilization"] == 1.25
        and "queue wait" in worker.explanation
    )

    memory = detect_memory_pressure(
        rss=900 * 1024 * 1024,
        limit=1000 * 1024 * 1024,
        growth_rate=10 * 1024 * 1024,
    )
    checks["D-LOOP-002"] = (
        memory is not None
        and memory.risk == "R3"
        and memory.evidence["seconds_to_limit"] is not None
        and "memory" in memory.summary
    )

    pool = detect_pool_saturation(
        name="primary",
        size=10,
        checked_out=9,
        waiters=4,
        max_connections=12,
    )
    checks["D-LOOP-003"] = (
        pool is not None
        and pool.kind == "pool_saturation"
        and pool.risk == "R3"
        and "capped" in pool.explanation
        and pool.proposal.endswith("to 12")
    )

    n_plus = detect_n_plus_one(
        [
            NPlusOneFinding(
                statement="SELECT * FROM users WHERE id = ?",
                fingerprint="abc",
                system="django",
                count=5,
                total_duration=0.2,
                average_duration=0.04,
                frames=("view (app.py:10)",),
                suggestion="use select_related or prefetch_related for the repeated relation",
            )
        ]
    )
    checks["D-LOOP-004"] = (
        len(n_plus) == 1
        and n_plus[0].kind == "n_plus_one"
        and "select_related" in n_plus[0].proposal
        and n_plus[0].evidence["frames"] == ["view (app.py:10)"]
    )

    blocking = detect_blocking_async(
        [Stall(1.0, 0.42), Stall(2.0, 0.03)],
        threshold=0.1,
        endpoint="/async",
    )
    checks["D-LOOP-005"] = (
        blocking is not None
        and blocking.kind == "blocking_async"
        and blocking.evidence["stalls"] == 1
        and blocking.evidence["maximum_ms"] == 420.0
        and "executor" in blocking.proposal
    )

    cache = detect_missing_cache(
        endpoint="/catalog",
        repeat_rate=0.8,
        average_duration=0.1,
    )
    checks["D-LOOP-006"] = (
        cache is not None
        and cache.kind == "missing_cache"
        and "cache" in cache.proposal
        and cache.evidence["repeat_rate"] == 0.8
    )

    leak = detect_leaky_worker(
        growth_bytes=1024 * 1024,
        limit_bytes=100 * 1024 * 1024,
        rss_bytes=80 * 1024 * 1024,
    )
    checks["D-LOOP-007"] = (
        leak is not None
        and leak.kind == "leaky_worker"
        and "max-requests" in leak.proposal
        and leak.evidence["usage_ratio"] == 0.8
    )

    cold = detect_cold_start(
        total_ms=1500.0,
        budget_ms=1000.0,
        phases=[
            {"name": "import", "duration_ms": 1100.0},
            {"name": "app_init", "duration_ms": 400.0},
        ],
    )
    checks["D-LOOP-008"] = (
        cold is not None
        and cold.kind == "cold_start"
        and "import" in cold.explanation
        and cold.evidence["total_ms"] == 1500.0
    )

    checks["none"] = all(
        finding is None
        for finding in (
            detect_worker_starvation(
                arrival_rate=1.0,
                workers=4,
                service_time=0.01,
                queue_wait=0.001,
            ),
            detect_memory_pressure(rss=100, limit=1000),
            detect_pool_saturation(name="p", size=10, checked_out=4),
            detect_blocking_async([Stall(0.0, 0.01)]),
            detect_missing_cache(
                endpoint="/write",
                repeat_rate=0.9,
                average_duration=0.1,
                idempotent=False,
            ),
            detect_leaky_worker(
                growth_bytes=0,
                limit_bytes=100,
                rss_bytes=80,
            ),
            detect_cold_start(total_ms=500.0, budget_ms=1000.0),
        )
    )

    findings = [item for item in (worker, memory, pool, blocking, cache, leak, cold) if item]
    ranked = rank_findings(findings)
    checks["ranking"] = (
        len(ranked) == len(findings)
        and all(
            ranked[index].score >= ranked[index + 1].score
            for index in range(len(ranked) - 1)
        )
    )
    checks["explain"] = all(
        "Evidence:" in explain(finding) and finding.summary in explain(finding)
        for finding in findings
    )
    payload = findings[0].as_dict() if findings else {}
    checks["shape"] = (
        payload.get("type") == "perf_finding"
        and "impact" in payload
        and "confidence" in payload
        and "proposal" in payload
    )
    checks["invalid"] = all(
        (
            _raises(lambda: PerfFinding("", "x", "", 1.0, 1.0)),
            _raises(lambda: PerfFinding("x", "x", "", 2.0, 1.0)),
            _raises(
                lambda: detect_worker_starvation(
                    arrival_rate=0.0,
                    workers=1,
                    service_time=1.0,
                    queue_wait=0.0,
                )
            ),
            _raises(
                lambda: detect_missing_cache(
                    endpoint="",
                    repeat_rate=1.0,
                    average_duration=0.0,
                )
            ),
        )
    )
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _raises(function: Any) -> bool:
    try:
        function()
    except PerformanceLoopError:
        return True
    return False


if __name__ == "__main__":
    raise SystemExit(main())
