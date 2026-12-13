import math
import os
import sys
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any, Optional

_KINDS = (
    (
        "spark",
        ("SPARK_HOME", "SPARK_APPLICATION_ID", "SPARK_JOB_ID", "SPARK_MASTER"),
        ("pyspark",),
    ),
    (
        "ray",
        ("RAY_JOB_ID", "RAY_ADDRESS", "RAY_NODE_ID"),
        ("ray",),
    ),
    (
        "dask",
        ("DASK_SCHEDULER", "DASK_DISTRIBUTED__SCHEDULER__ADDRESS"),
        ("dask",),
    ),
    ("flink", ("FLINK_JOB_ID",), ("pyflink",)),
    ("beam", ("BEAM_PIPELINE_OPTIONS",), ("apache_beam",)),
)

_FORBIDDEN_METADATA = frozenset(
    {
        "data",
        "dataset",
        "payload",
        "records",
        "rows",
        "sample",
        "schema",
    }
)

@dataclass(frozen=True)
class BatchRuntime:
    name: str
    runtime: str
    detected_by: str
    metadata: dict[str, str] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "runtime": self.runtime,
            "detected_by": self.detected_by,
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True)
class BatchJobMetrics:
    tasks: Optional[int] = None
    stages: Optional[int] = None
    partitions: Optional[int] = None
    records: Optional[int] = None
    failures: Optional[int] = None
    duration_ms: Optional[float] = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "tasks": self.tasks,
            "stages": self.stages,
            "partitions": self.partitions,
            "records": self.records,
            "failures": self.failures,
            "duration_ms": self.duration_ms,
        }


def detect_batch_runtime(
    env: Optional[Mapping[str, str]] = None,
    modules: Optional[Iterable[str]] = None,
) -> BatchRuntime:
    values = dict(os.environ if env is None else env)
    loaded = tuple(sys.modules if modules is None else modules)
    for name, env_keys, module_names in _KINDS:
        matched_env = tuple(key for key in env_keys if key in values)
        if matched_env:
            return BatchRuntime(
                name,
                name,
                "environment",
                {"env_keys": ",".join(matched_env)},
            )
        matched_module = next(
            (item for item in module_names if _module_loaded(item, loaded)),
            "",
        )
        if matched_module:
            return BatchRuntime(
                name,
                name,
                "module",
                {"module": matched_module},
            )
    return BatchRuntime("none", "python", "none")


def collect_batch_metrics(
    metrics: Optional[Mapping[str, Any]] = None,
) -> BatchJobMetrics:
    values = dict(metrics or {})
    return BatchJobMetrics(
        tasks=_integer(values.get("tasks")),
        stages=_integer(values.get("stages")),
        partitions=_integer(values.get("partitions")),
        records=_integer(values.get("records")),
        failures=_integer(values.get("failures")),
        duration_ms=_number(values.get("duration_ms")),
    )


def batch_job_event(
    name: str = "",
    *,
    runtime: Optional[BatchRuntime] = None,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    status: str = "ok",
    metrics: Optional[Mapping[str, Any]] = None,
    metadata: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    modules: Optional[Iterable[str]] = None,
) -> dict[str, Any]:
    current = detect_batch_runtime(env, modules) if runtime is None else runtime
    stats = collect_batch_metrics(metrics)
    event = {
        "type": "batch_job",
        **current.as_dict(),
        "name": str(name)[:200],
        "status": _status(status),
        "metrics": stats.as_dict(),
        "metadata": _metadata(metadata),
    }
    if handler is not None:
        handler(event)
    return event


def _module_loaded(name: str, loaded: tuple[str, ...]) -> bool:
    return any(item == name or item.startswith(name + ".") for item in loaded)


def _status(value: Any) -> str:
    text = str(value or "ok").lower()
    return text if text in {"ok", "error", "skipped"} else "unknown"


def _integer(value: Any) -> Optional[int]:
    if isinstance(value, bool):
        return None
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if number >= 0 else None


def _number(value: Any) -> Optional[float]:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) and number >= 0 else None


def _metadata(value: Optional[Mapping[str, Any]]) -> dict[str, str]:
    if not isinstance(value, Mapping):
        return {}
    result: dict[str, str] = {}
    for key, item in value.items():
        if not isinstance(key, str) or key.lower() in _FORBIDDEN_METADATA:
            continue
        if not isinstance(item, (str, int, float)):
            continue
        result[key[:64]] = str(item)[:200]
        if len(result) >= 16:
            break
    return result


__all__ = [
    "BatchJobMetrics",
    "BatchRuntime",
    "batch_job_event",
    "collect_batch_metrics",
    "detect_batch_runtime",
]
