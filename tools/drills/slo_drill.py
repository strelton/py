import json

from strelton.slo import SLO, SLODefinition


def main() -> int:
    slo = SLO(SLODefinition("checkout", target=0.95, latency_threshold_ms=200))
    for _ in range(95):
        slo.record(success=True, latency_ms=100)
    for _ in range(5):
        slo.record(success=False, latency_ms=100)
    healthy = slo.snapshot()
    checks = {
        "ratio": healthy["success_ratio"] == 0.95,
        "ok": healthy["status"] == "ok" and healthy["total"] == 100,
    }
    for _ in range(10):
        slo.record(success=True, latency_ms=500)
    degraded = slo.snapshot()
    checks["latency"] = degraded["good"] == 95 and degraded["status"] == "burning"
    checks["budget"] = degraded["burn_rate"] > 0 and degraded["error_budget_remaining"] < 1
    empty = SLO(SLODefinition("empty", target=0.9)).snapshot()
    checks["empty"] = empty["total"] == 0 and empty["success_ratio"] == 1.0
    try:
        SLODefinition("bad", target=0)
    except ValueError:
        checks["invalid"] = True
    else:
        checks["invalid"] = False
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
