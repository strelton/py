import json

from strelton.verification import ChangeRecord, Verification


def main() -> int:
    verification = Verification(min_samples=30)
    baseline = {
        "latency_p50": 100.0,
        "latency_p99": 200.0,
        "error_rate": 0.01,
        "throughput": 1000.0,
    }
    improved = verification.evaluate(
        baseline,
        {"latency_p50": 80.0, "latency_p99": 180.0, "error_rate": 0.01, "throughput": 1100.0},
        samples=100,
        headroom={"latency_p50": -30.0},
    )
    checks = {
        "improved": improved.verdict == "improved",
        "confidence": improved.confidence > 0.5,
        "delta": improved.deltas["latency_p50"] == -20.0,
    }
    guarded = verification.evaluate(
        baseline,
        {"latency_p50": 70.0, "latency_p99": 190.0, "error_rate": 0.05, "throughput": 1200.0},
        samples=100,
    )
    checks["error_guard"] = guarded.verdict == "regressed" and "error_rate_guard" in guarded.reasons
    aa = verification.evaluate(baseline, dict(baseline), samples=100)
    checks["aa"] = aa.verdict == "inconclusive"
    refused = verification.evaluate(
        baseline,
        {"latency_p50": 10.0, "latency_p99": 190.0, "error_rate": 0.01, "throughput": 1000.0},
        samples=100,
        headroom={"latency_p50": -20.0},
    )
    checks["headroom"] = refused.verdict == "refused"
    small = verification.evaluate(baseline, baseline, samples=2)
    checks["samples"] = small.verdict == "inconclusive" and "insufficient_samples" in small.reasons

    record = ChangeRecord("workers", {"workers": 4}, {"workers": 6})
    try:
        verification.apply(record)
    except PermissionError:
        checks["approval_required"] = True
    else:
        checks["approval_required"] = False
    checks["apply"] = verification.apply(record, reviewer="owner")
    checks["undo"] = verification.undo(record) == {"workers": 4}
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
