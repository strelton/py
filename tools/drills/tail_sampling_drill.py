import json

from strelton.tail_sampling import TailSampler, sample_errors


def main() -> int:
    now = 0.0
    sampler = TailSampler(max_events=3, base_rate=0.0, window_seconds=5.0, clock=lambda: now)
    error = {"type": "exception", "message": "boom", "trace_id": "a" * 32}
    normal = {"type": "event", "message": "ok", "trace_id": "b" * 32}
    sampled = {"type": "event", "message": "kept", "trace_id": "c" * 32}
    checks = {
        "error_kept": sampler.consider(error, sampled=False).keep,
        "head_sampled_kept": sampler.consider(sampled, sampled=True).keep,
        "normal_buffered": sampler.consider(normal).buffered,
    }
    for index in range(5):
        sampler.consider({"type": "event", "message": str(index), "trace_id": f"{index:032x}"})
    checks["bounded"] = sampler.stats()["buffered"] == 3
    checks["evicted"] = sampler.stats()["evicted"] == 3
    checks["zero_rate_flush"] = sampler.flush(now=100.0) == []
    sampler.clear()
    sampler = TailSampler(max_events=10, base_rate=1.0, window_seconds=5.0, clock=lambda: now)
    sampler.consider(normal)
    checks["deadline_release"] = len(sampler.flush(now=100.0)) == 1
    sampler = TailSampler(max_events=10, base_rate=1.0, window_seconds=5.0, clock=lambda: now)
    sampler.consider(normal)
    checks["not_released_early"] = sampler.flush(now=1.0) == []
    checks["errors_always_kept"] = len(
        sample_errors([error, normal], base_rate=0.0)
    ) == 1
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
