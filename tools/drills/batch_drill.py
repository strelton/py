import json

from strelton.runtime.batch import (
    batch_job_event,
    collect_batch_metrics,
    detect_batch_runtime,
)


def main() -> int:
    spark = detect_batch_runtime({"SPARK_APPLICATION_ID": "app"}, modules=())
    ray = detect_batch_runtime({}, modules=("ray",))
    dask = detect_batch_runtime(
        {"DASK_SCHEDULER": "tcp://scheduler:8786"},
        modules=(),
    )
    unknown = detect_batch_runtime({}, modules=())
    stats = collect_batch_metrics(
        {
            "tasks": 10,
            "stages": 3,
            "partitions": 8,
            "records": 1000,
            "failures": 0,
            "duration_ms": 12.5,
        }
    )
    events: list[dict] = []
    event = batch_job_event(
        "etl",
        runtime=spark,
        status="ok",
        metrics={
            "tasks": 10,
            "stages": 3,
            "partitions": 8,
            "records": 1000,
            "failures": 0,
            "duration_ms": 12.5,
            "payload": "secret",
        },
        metadata={"data": "secret", "cluster": "c1"},
        handler=events.append,
    )
    checks = {
        "spark": spark.name == "spark"
        and spark.detected_by == "environment"
        and spark.metadata == {"env_keys": "SPARK_APPLICATION_ID"},
        "ray": ray.name == "ray" and ray.detected_by == "module",
        "dask": dask.name == "dask" and dask.detected_by == "environment",
        "unknown": unknown.name == "none",
        "metrics": stats.tasks == 10
        and stats.stages == 3
        and stats.partitions == 8
        and stats.records == 1000
        and stats.failures == 0
        and stats.duration_ms == 12.5,
        "metadata": event["metadata"] == {"cluster": "c1"},
        "bad": collect_batch_metrics(
            {"tasks": -1, "duration_ms": float("inf")}
        ).tasks
        is None,
    }
    checks["event"] = (
        event["type"] == "batch_job"
        and event["name"] == "etl"
        and event["metrics"]["tasks"] == 10
        and "payload" not in event["metrics"]
        and events[0]["name"] == "etl"
    )
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
