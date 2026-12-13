import json
import os
import sys
import time
from collections.abc import Iterator, Mapping
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

_PLATFORMS = ("databricks", "sagemaker", "vertex-ai", "azure-ml")


@dataclass(frozen=True)
class MLJobPlatform:
    name: str
    driver: bool
    job_id: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "platform": self.name,
            "driver": self.driver,
            "job_id": self.job_id,
        }


@dataclass
class MLJobSummary:
    platform: str
    job_id: str
    driver: bool
    tasks: int = 0
    workers: int = 0
    stages: int = 0
    records: int = 0
    failures: int = 0
    status: str = "ok"
    started: float = field(default_factory=time.perf_counter, repr=False)

    def task(self, count: int = 1) -> None:
        self.tasks += _positive("count", count)

    def worker(self, count: int = 1) -> None:
        self.workers += _positive("count", count)

    def stage(self, count: int = 1) -> None:
        self.stages += _positive("count", count)

    def record(self, count: int) -> None:
        self.records += _positive("count", count)

    def failure(self, count: int = 1) -> None:
        self.failures += _positive("count", count)
        self.status = "error"

    def as_dict(self) -> dict[str, Any]:
        return {
            "platform": self.platform,
            "job_id": self.job_id,
            "driver": self.driver,
            "tasks": self.tasks,
            "workers": self.workers,
            "stages": self.stages,
            "records": self.records,
            "failures": self.failures,
            "status": self.status,
            "duration_ms": round((time.perf_counter() - self.started) * 1000.0, 3),
        }


def detect_ml_job_platform(
    env: Optional[Mapping[str, str]] = None,
    *,
    modules: Optional[list[str]] = None,
) -> Optional[MLJobPlatform]:
    values = dict(os.environ if env is None else env)
    loaded = modules if modules is not None else list(sys.modules)
    if _has(values, "DATABRICKS_RUNTIME_VERSION", "DATABRICKS_JOB_ID", "DB_IS_DRIVER"):
        return MLJobPlatform(
            "databricks",
            _truthy(values.get("DB_IS_DRIVER")),
            _text(values.get("DATABRICKS_JOB_ID") or values.get("DATABRICKS_CLUSTER_ID")),
        )
    if _has(values, "SM_TRAINING_ENV", "SM_HOSTS", "SM_CURRENT_HOST", "TRAINING_JOB_NAME"):
        return MLJobPlatform(
            "sagemaker",
            _sagemaker_driver(values),
            _text(values.get("TRAINING_JOB_NAME")),
        )
    if _has(values, "CLOUD_ML_JOB_ID", "CLOUD_ML_REGION", "AIP_JOB_NAME"):
        return MLJobPlatform(
            "vertex-ai",
            True,
            _text(values.get("CLOUD_ML_JOB_ID") or values.get("AIP_JOB_NAME")),
        )
    if _has(values, "AZUREML_RUN_ID", "AZUREML_ARM_WORKSPACE_NAME"):
        return MLJobPlatform(
            "azure-ml",
            True,
            _text(values.get("AZUREML_RUN_ID")),
        )
    if _module_loaded(loaded, "databricks"):
        return MLJobPlatform("databricks", False, "")
    if _module_loaded(loaded, "sagemaker"):
        return MLJobPlatform("sagemaker", False, "")
    if _module_loaded(loaded, "google.cloud.aiplatform"):
        return MLJobPlatform("vertex-ai", True, "")
    if _module_loaded(loaded, "azureml"):
        return MLJobPlatform("azure-ml", True, "")
    return None


@contextmanager
def track_ml_job(
    platform: Optional[str] = None,
    job_id: str = "",
    *,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    modules: Optional[list[str]] = None,
) -> Iterator[MLJobSummary]:
    detected = detect_ml_job_platform(env, modules=modules)
    name = (
        _platform(platform)
        if platform is not None
        else (detected.name if detected else "unknown")
    )
    driver = (
        detected.driver
        if detected is not None and (platform is None or detected.name == name)
        else False
    )
    summary = MLJobSummary(
        platform=name,
        job_id=_text(job_id) or (detected.job_id if detected else ""),
        driver=driver,
    )
    try:
        yield summary
    except Exception:
        summary.failure()
        raise
    finally:
        if handler is not None:
            handler({"type": "ml_job", **summary.as_dict()})


def ml_job_event(
    summary: MLJobSummary,
    *,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> dict[str, Any]:
    event = {"type": "ml_job", **summary.as_dict()}
    if handler is not None:
        handler(event)
    return event


def databricks_job(
    job_id: str = "",
    *,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> AbstractContextManager[MLJobSummary]:
    return track_ml_job("databricks", job_id, handler=handler)


def sagemaker_job(
    job_id: str = "",
    *,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> AbstractContextManager[MLJobSummary]:
    return track_ml_job("sagemaker", job_id, handler=handler)


def vertex_job(
    job_id: str = "",
    *,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> AbstractContextManager[MLJobSummary]:
    return track_ml_job("vertex-ai", job_id, handler=handler)


def azure_ml_job(
    job_id: str = "",
    *,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> AbstractContextManager[MLJobSummary]:
    return track_ml_job("azure-ml", job_id, handler=handler)


def _platform(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("platform is required")
    name = value.strip().lower()[:64]
    if name not in _PLATFORMS:
        raise ValueError("unsupported platform")
    return name


def _sagemaker_driver(values: Mapping[str, str]) -> bool:
    current = _text(values.get("SM_CURRENT_HOST"))
    if not current:
        return False
    hosts = values.get("SM_HOSTS", "")
    if not isinstance(hosts, str) or not hosts.strip():
        return False
    try:
        parsed = json.loads(hosts)
    except (TypeError, ValueError):
        return False
    return isinstance(parsed, list) and bool(parsed) and parsed[0] == current


def _has(values: Mapping[str, str], *keys: str) -> bool:
    return any(str(values.get(key, "")).strip() for key in keys)


def _truthy(value: Any) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def _text(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        return ""
    return value.strip()[:128]


def _module_loaded(modules: list[str], name: str) -> bool:
    return any(item == name or item.startswith(name + ".") for item in modules)


def _positive(label: str, value: int) -> int:
    if type(value) is not int or value < 1:
        raise ValueError(f"{label} must be a positive integer")
    return value


__all__ = [
    "MLJobPlatform",
    "MLJobSummary",
    "azure_ml_job",
    "databricks_job",
    "detect_ml_job_platform",
    "ml_job_event",
    "sagemaker_job",
    "track_ml_job",
    "vertex_job",
]
