import asyncio
import gc
import json

from strelton.health import (
    GCMonitor,
    LoopLagMonitor,
    cgroup_facts,
    interpreter_facts,
    memory_facts,
    snapshot,
)


def main() -> int:
    checks: dict[str, bool] = {}
    facts = interpreter_facts()
    checks["interpreter"] = (
        isinstance(facts["implementation"], str)
        and facts["implementation"] != ""
        and isinstance(facts["version"], str)
        and isinstance(facts["free_threaded"], bool)
        and isinstance(facts["extensions"], list)
    )

    memory = memory_facts()
    checks["memory"] = (
        isinstance(memory["rss_bytes"], int)
        and memory["rss_bytes"] > 0
        and isinstance(memory["peak_rss_bytes"], int)
        and isinstance(memory["threads"], int)
        and memory["threads"] > 0
        and isinstance(memory["file_descriptors"], int)
        and memory["file_descriptors"] > 0
        and isinstance(memory["sockets"], int)
        and memory["sockets"] >= 0
    )

    cgroup = cgroup_facts()
    checks["cgroup"] = (
        cgroup["version"] in (1, 2)
        and (
            cgroup["memory_limit_bytes"] is None
            or cgroup["memory_limit_bytes"] > 0
        )
        and (
            cgroup["memory_headroom_bytes"] is None
            or cgroup["memory_headroom_bytes"] >= 0
        )
    )

    monitor = GCMonitor()
    monitor.start()
    for _ in range(20):
        gc.collect()
    monitor.stop()
    gc_snapshot = monitor.snapshot()
    checks["gc"] = (
        isinstance(gc_snapshot["collections"], list)
        and len(gc_snapshot["collections"]) == 3
        and isinstance(gc_snapshot["pauses_ms"], list)
        and gc_snapshot["max_pause_ms"] >= 0
        and gc_snapshot["total_pause_ms"] >= 0
        and isinstance(gc_snapshot["collected"], list)
    )

    loop_snapshot = asyncio.run(_loop())
    checks["loop"] = (
        loop_snapshot["count"] >= 1
        and loop_snapshot["max_ms"] >= 0
        and sum(loop_snapshot["buckets"]) == loop_snapshot["count"]
    )

    whole = snapshot()
    checks["snapshot"] = (
        set(whole) == {"interpreter", "memory", "cgroup", "gc"}
        and isinstance(json.dumps(whole), str)
    )
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


async def _loop() -> dict[str, object]:
    monitor = LoopLagMonitor(interval=0.005)
    monitor.start()
    await asyncio.sleep(0.04)
    snapshot_value = monitor.snapshot()
    stopped = await monitor.stop()
    return stopped if isinstance(stopped, dict) else snapshot_value


if __name__ == "__main__":
    raise SystemExit(main())
