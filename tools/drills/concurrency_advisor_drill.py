import json

from strelton.concurrency_advisor import ConcurrencyAdvisor


def main() -> int:
    advisor = ConcurrencyAdvisor()
    saturated = advisor.analyze(
        pool_utilization=0.95,
        pool_wait_ms=30,
        pool_size=10,
        loop_lag_ms=180,
        cpu_utilization=0.9,
        queue_depth=20,
        workers=4,
    )
    kinds = {item.kind for item in saturated}
    checks = {
        "pool": "pool_saturation" in kinds,
        "workers": "worker_starvation" in kinds,
        "pool_suggested": any(
            item.kind == "pool_saturation" and item.suggested == 15.0
            for item in saturated
        ),
        "worker_suggested": any(
            item.kind == "worker_starvation" and item.suggested == 6.0
            for item in saturated
        ),
        "confidence": all(0.0 <= item.confidence <= 1.0 for item in saturated),
        "advisory": all(item.risk in {"low", "medium", "high"} for item in saturated),
    }
    idle = advisor.analyze(
        pool_utilization=0.1,
        pool_size=10,
        cpu_utilization=0.1,
        queue_depth=0,
        workers=8,
    )
    checks["over_provisioned"] = any(item.kind == "over_provisioned" for item in idle)
    healthy = advisor.analyze(
        pool_utilization=0.5,
        pool_size=10,
        loop_lag_ms=5,
        cpu_utilization=0.5,
        queue_depth=0,
        workers=4,
    )
    checks["healthy"] = healthy == ()
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
