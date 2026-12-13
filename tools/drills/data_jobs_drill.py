import asyncio
import json
from contextlib import suppress

from strelton.runtime.data_jobs import (
    DataOperationMonitor,
    instrument_data_operation,
    ray_job,
    spark_job,
    track_job,
)


def main() -> int:
    events: list[dict] = []
    monitor = DataOperationMonitor(max_operations=2, handler=events.append)
    monitor.record("pandas", "read_csv", duration_ms=10, rows=2)
    monitor.record("polars", "filter", duration_ms=20, rows=3)

    @instrument_data_operation(
        library="pandas",
        operation="apply",
        monitor=monitor,
    )
    def apply(values: list[int]) -> list[int]:
        return [value * 2 for value in values]

    applied = apply([1, 2, 3, 4])
    summary = monitor.summary()
    event = monitor.event()

    async_monitor = DataOperationMonitor()
    sampled = DataOperationMonitor(sample_rate=0.0)

    @instrument_data_operation(
        library="polars",
        operation="scan",
        monitor=async_monitor,
    )
    async def scan() -> list[int]:
        return [1, 2]

    async_found = asyncio.run(scan())
    dropped = sampled.record("pandas", "merge", duration_ms=1, rows=1)

    job_events: list[dict] = []
    with spark_job("job-1", handler=job_events.append) as spark:
        spark.task(2)
        spark.stage()
        spark.partition(4)
        spark.add_records(100)
    with ray_job("job-2", handler=job_events.append) as ray:
        ray.task()
        ray.add_records(5)
        ray.failure()
    with suppress(RuntimeError), track_job("dask", "job-3", handler=job_events.append) as dask:
        dask.task()
        raise RuntimeError("secret failure")

    error_monitor = DataOperationMonitor()

    @instrument_data_operation(
        library="pandas",
        operation="explode",
        monitor=error_monitor,
    )
    def explode() -> None:
        raise RuntimeError("secret failure")

    with suppress(RuntimeError):
        explode()

    invalid = 0
    for call in (
        lambda: DataOperationMonitor(sample_rate=1.1),
        lambda: DataOperationMonitor(max_operations=0),
        lambda: monitor.record("", "read", duration_ms=1),
        lambda: monitor.record("pandas", "read", duration_ms=-1),
        lambda: monitor.record("pandas", "read", duration_ms=1, rows=-1),
    ):
        try:
            call()
        except ValueError:
            invalid += 1
    try:
        with track_job(""):
            pass
    except ValueError:
        invalid += 1
    try:
        with spark_job() as job:
            job.task(0)
    except ValueError:
        invalid += 1

    spark_event = job_events[0]
    ray_event = job_events[1]
    dask_event = job_events[2]
    checks = {
        "data": applied == [2, 4, 6, 8]
        and summary["operations"] == 2
        and summary["libraries"] == {"pandas": 1, "polars": 1}
        and summary["rows"] == 7
        and summary["errors"] == 0
        and event["type"] == "data_operations",
        "sampling": dropped is None
        and sampled.summary()["dropped"] == 1
        and async_found == [1, 2]
        and async_monitor.summary()["operations"] == 1,
        "spark": spark_event["runtime"] == "spark"
        and spark_event["tasks"] == 2
        and spark_event["stages"] == 1
        and spark_event["partitions"] == 4
        and spark_event["records"] == 100
        and spark_event["status"] == "ok",
        "ray": ray_event["runtime"] == "ray"
        and ray_event["tasks"] == 1
        and ray_event["records"] == 5
        and ray_event["failures"] == 1
        and ray_event["status"] == "error",
        "exception": dask_event["runtime"] == "dask"
        and dask_event["failures"] == 1
        and dask_event["status"] == "error"
        and error_monitor.summary()["errors"] == 1,
        "privacy": "secret" not in json.dumps(job_events).lower()
        and "secret" not in json.dumps(events).lower(),
        "invalid": invalid == 7,
    }
    monitor.reset()
    async_monitor.reset()
    checks["reset"] = (
        monitor.summary()["operations"] == 0
        and async_monitor.summary()["operations"] == 0
    )
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
