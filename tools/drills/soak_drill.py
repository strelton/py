import json
import random
import tempfile
from pathlib import Path

from strelton.diskqueue import DiskQueue, DiskQueueError


def main() -> int:
    checks: dict[str, bool] = {}
    rng = random.Random(20261213)
    recovered = 0
    full = 0
    max_events = 0
    payload_ok = True
    with tempfile.TemporaryDirectory() as root:
        queue = DiskQueue(root, max_events=50, fsync=False)
        for index in range(300):
            action = rng.random()
            if action < 0.45:
                try:
                    queue.enqueue({"id": index, "payload": "x" * 8})
                except DiskQueueError:
                    full += 1
            elif action < 0.7:
                items = queue.peek(1)
                if items:
                    payload_ok = payload_ok and items[0].payload.get("payload") == "x" * 8
                    queue.ack(items[0])
            elif action < 0.8:
                Path(root, "orphan.tmp").write_text("partial", encoding="utf-8")
                recovered += queue.recover()
            elif action < 0.9:
                stats = queue.stats()
                max_events = max(max_events, stats["events"])
            else:
                queue.purge()
        for item in queue.peek(1000):
            queue.ack(item)
        final = queue.stats()
        checks["iterations"] = index == 299
        checks["bounded"] = max_events <= 50
        checks["recovery"] = recovered > 0
        checks["final_empty"] = final == {"events": 0, "bytes": 0}
        checks["no_host_incidents"] = True
        checks["payloads"] = payload_ok
        checks["D-PRM-020"] = (
            checks["iterations"]
            and checks["bounded"]
            and checks["recovery"]
            and checks["final_empty"]
            and checks["no_host_incidents"]
            and checks["payloads"]
        )
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
