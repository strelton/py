import asyncio
import json

from strelton.profiling import (
    AllocationProfiler,
    AsyncProfiler,
    LockAnalyzer,
    MonitoringProfiler,
    ProfileLinker,
    SamplingProfiler,
)


def busy() -> int:
    total = 0
    for index in range(200000):
        total += index % 7
    return total


async def async_busy() -> None:
    await asyncio.sleep(0.01)


def main() -> int:
    linker = ProfileLinker()
    linker.bind("span-1")
    profiler = SamplingProfiler(interval=0.001, limit=50, depth=1, linker=linker)
    profiler.start()
    busy()
    profiler.stop()
    checks = {
        "sampling": profiler.summary()["samples"] > 0,
        "linked": bool(linker.stacks("span-1")),
        "link_summary": linker.summary()["linked_spans"] == 1,
    }
    linker.unbind()

    async def run_async() -> dict:
        profiler = AsyncProfiler()
        task = asyncio.create_task(async_busy(), name="worker")
        await asyncio.sleep(0)
        rows = profiler.sample()
        await task
        return {"rows": rows, "summary": profiler.summary()}

    async_result = asyncio.run(run_async())
    checks["async"] = async_result["summary"]["samples"] > 0
    checks["async_task"] = any(row["task"] == "worker" for row in async_result["rows"])

    allocation = AllocationProfiler(max_bytes=64 * 1024 * 1024).start()
    _blob = [bytearray(1024) for _ in range(100)]
    allocation_result = allocation.summary()
    allocation.stop()
    del _blob
    checks["allocation"] = allocation_result["total_bytes"] > 0
    checks["allocation_metadata"] = all(
        "file" in item and "line" in item and "size_bytes" in item
        for item in allocation_result["top"]
    )
    checks["allocation_no_data"] = "blob" not in json.dumps(allocation_result)

    locks = LockAnalyzer()
    for state in ("cpu", "cpu", "lock", "io", "gil"):
        locks.observe(state)
    checks["locks"] = locks.summary()["waiting_ratio"] == 0.4

    monitoring = MonitoringProfiler(tool_id=5)
    if monitoring.summary()["available"]:
        monitoring.start()
        busy()
        monitoring.stop()
        checks["monitoring"] = monitoring.summary()["events"] > 0
    else:
        checks["monitoring"] = True
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
