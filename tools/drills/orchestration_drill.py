import asyncio
import contextlib
import json

from strelton.orchestration import (
    airflow_task,
    dagster_op,
    dataset_counts,
    dbt_model,
    freshness,
    kedro_node,
    luigi_task,
    prefect_task,
    snakemake_rule,
)


def main() -> int:
    events: list[dict] = []

    @airflow_task("extract", handler=events.append)
    def extract() -> str:
        return "rows"

    @dagster_op(handler=events.append)
    def transform() -> str:
        return "table"

    @prefect_task("load", handler=events.append)
    def load() -> str:
        raise RuntimeError("warehouse down")

    @airflow_task("async", handler=events.append)
    async def async_task() -> str:
        return "ok"

    checks = {
        "airflow": extract() == "rows" and events[-1]["kind"] == "airflow",
        "dagster": transform() == "table" and events[-1]["kind"] == "dagster",
        "async": asyncio.run(async_task()) == "ok"
        and events[-1]["task"] == "async",
    }
    with contextlib.suppress(RuntimeError):
        load()
    checks["failure"] = (
        events[-1]["state"] == "failed"
        and events[-1]["error_type"] == "RuntimeError"
    )
    stale = freshness("daily", last_success=0.0, expected_interval_seconds=60, now=120)
    fresh = freshness("daily", last_success=100.0, expected_interval_seconds=60, now=120)
    checks["stale"] = stale["stale"] and stale["lag_seconds"] == 120
    checks["fresh"] = not fresh["stale"] and fresh["lag_seconds"] == 20

    for decorator, kind in (
        (luigi_task, "luigi"),
        (kedro_node, "kedro"),
        (snakemake_rule, "snakemake"),
        (dbt_model, "dbt"),
    ):
        @decorator("node", handler=events.append)
        def node(value: str = kind) -> str:
            return value

        checks[kind] = node() == kind and events[-1]["kind"] == kind

    dataset = dataset_counts(
        "orders", rows=10, size_bytes=2048, duration_ms=1.5, handler=events.append
    )
    checks["dataset"] = (
        dataset["rows"] == 10
        and dataset["bytes"] == 2048
        and events[-1]["type"] == "orchestration.dataset"
    )
    try:
        dataset_counts("bad", rows=-1)
    except ValueError:
        checks["dataset_invalid"] = True
    else:
        checks["dataset_invalid"] = False
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
