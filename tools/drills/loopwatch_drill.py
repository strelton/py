import asyncio
import json
import time

from strelton.loopwatch import LoopStallSampler, LoopWatchError


def main() -> int:
    checks: dict[str, bool] = {}
    sampler = LoopStallSampler(threshold=0.1, limit=2, started_at=1.0)
    sampler.beat(at=1.0)
    checks["no_stall"] = abs(sampler.beat(at=1.05) - 0.05) < 1e-9
    checks["stall"] = abs(sampler.beat(at=1.5) - 0.45) < 1e-9
    checks["limit"] = (
        abs(sampler.beat(at=2.0) - 0.5) < 1e-9
        and len(sampler.stalls()) == 2
        and abs(sampler.stalls()[-1].duration - 0.5) < 1e-9
    )
    summary = sampler.summary()
    checks["summary"] = (
        summary["count"] == 2
        and summary["maximum_ms"] == 500.0
        and summary["total_ms"] == 950.0
        and summary["threshold_ms"] == 100.0
    )
    checks["reset"] = sampler.reset() is None and sampler.summary()["count"] == 0
    checks["invalid"] = all(
        (
            _raises(lambda: LoopStallSampler(threshold=0)),
            _raises(lambda: LoopStallSampler(limit=0)),
            _raises(lambda: LoopStallSampler(interval=0)),
            _raises(lambda: sampler.beat(at=0.5)),
        )
    )
    sampler.start()
    time.sleep(0.08)
    sampler.stop()
    checks["thread"] = sampler._thread is None

    async def run_async() -> LoopStallSampler:
        async_sampler = LoopStallSampler(threshold=0.01, interval=0.005)
        async_sampler.start_async()
        await asyncio.sleep(0.03)
        await async_sampler.stop_async()
        return async_sampler

    checks["async"] = asyncio.run(run_async())._task is None
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _raises(function) -> bool:
    try:
        function()
    except LoopWatchError:
        return True
    return False


if __name__ == "__main__":
    raise SystemExit(main())
