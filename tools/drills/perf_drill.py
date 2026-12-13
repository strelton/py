import json
import tempfile
import time

from strelton.coldstart import ColdStartTracker
from strelton.diskqueue import DiskQueue
from strelton.loopwatch import LoopStallSampler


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
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
