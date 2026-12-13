import math
import os
import sys
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any, Optional

_KINDS = (
    (
        "papermill",
        ("PAPERMILL_INPUT", "PAPERMILL_OUTPUT", "PAPERMILL_PARAMETERS"),
        ("papermill",),
    ),
    (
        "databricks",
        ("DATABRICKS_RUNTIME_VERSION", "DATABRICKS_JOB_ID", "DB_IS_DRIVER"),
        ("databricks",),
    ),
    (
        "sagemaker",
        ("SM_TRAINING_ENV", "SM_HOSTS", "SM_CURRENT_HOST"),
        ("sagemaker",),
    ),
    (
        "vertex-ai",
        ("CLOUD_ML_JOB_ID", "CLOUD_ML_REGION"),
        ("google.cloud.aiplatform",),
    ),
    (
        "azure-ml",
        ("AZUREML_RUN_ID", "AZUREML_ARM_WORKSPACE_NAME"),
        ("azureml",),
    ),
    (
        "kaggle",
        ("KAGGLE_KERNEL_RUN_TYPE", "KAGGLE_URL_BASE"),
        ("kaggle",),
    ),
    ("colab", ("COLAB_GPU", "COLAB_RELEASE_TAG"), ("google.colab",)),
    (
        "jupyter",
        ("JPY_SESSION_NAME", "JPY_PARENT_PID", "JPY_INTERRUPT_EVENT"),
        ("ipykernel", "IPython"),
    ),
)

_FORBIDDEN_METADATA = frozenset(
    {
        "cell",
        "cells",
        "code",
        "input",
        "output",
        "outputs",
        "source",
        "stderr",
        "stdout",
    }
)


@dataclass(frozen=True)
class NotebookEnvironment:
    kind: str
    runtime: str
    interactive: bool
    batch: bool
    detected_by: str
    metadata: dict[str, str] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "runtime": self.runtime,
            "interactive": self.interactive,
            "batch": self.batch,
            "detected_by": self.detected_by,
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True)
class NotebookPrivacy:
    capture_source: bool = False
    capture_outputs: bool = False
    capture_locals: bool = False
    consent_default: str = "strict"
    reason: str = "notebook"

    def as_dict(self) -> dict[str, Any]:
        return {
            "capture_source": self.capture_source,
            "capture_outputs": self.capture_outputs,
            "capture_locals": self.capture_locals,
            "consent_default": self.consent_default,
            "reason": self.reason,
        }


def detect_notebook_environment(
    env: Optional[Mapping[str, str]] = None,
    modules: Optional[Iterable[str]] = None,
) -> NotebookEnvironment:
    values = dict(os.environ if env is None else env)
    loaded = tuple(sys.modules if modules is None else modules)
    for kind, env_keys, module_names in _KINDS:
        matched_env = tuple(key for key in env_keys if key in values)
        if matched_env:
            interactive = kind in {"jupyter", "colab"}
            return NotebookEnvironment(
                kind,
                kind,
                interactive,
                not interactive,
                "environment",
                {"env_keys": ",".join(matched_env)},
            )
        matched_module = next(
            (item for item in module_names if _module_loaded(item, loaded)),
            "",
        )
        if matched_module:
            interactive = kind in {"jupyter", "colab"}
            return NotebookEnvironment(
                kind,
                kind,
                interactive,
                not interactive,
                "module",
                {"module": matched_module},
            )
    return NotebookEnvironment("none", "python", False, False, "none")


def notebook_privacy(
    environment: Optional[NotebookEnvironment] = None,
) -> NotebookPrivacy:
    current = detect_notebook_environment() if environment is None else environment
    reason = "notebook" if current.interactive else "batch-notebook"
    return NotebookPrivacy(reason=reason)


def notebook_job_event(
    name: str = "",
    *,
    environment: Optional[NotebookEnvironment] = None,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    status: str = "ok",
    metrics: Optional[Mapping[str, Any]] = None,
    metadata: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
    modules: Optional[Iterable[str]] = None,
) -> dict[str, Any]:
    current = (
        detect_notebook_environment(env, modules)
        if environment is None
        else environment
    )
    values = dict(metrics or {})
    event = {
        "type": "notebook_job",
        **current.as_dict(),
        "name": str(name)[:200],
        "status": _status(status),
        "cell_count": _integer(values.get("cell_count")),
        "execution_count": _integer(values.get("execution_count")),
        "duration_ms": _number(values.get("duration_ms")),
        "metadata": _metadata(metadata),
        "privacy": notebook_privacy(current).as_dict(),
    }
    if handler is not None:
        handler(event)
    return event


def is_notebook(
    env: Optional[Mapping[str, str]] = None,
    modules: Optional[Iterable[str]] = None,
) -> bool:
    return detect_notebook_environment(env, modules).kind != "none"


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
    "NotebookEnvironment",
    "NotebookPrivacy",
    "detect_notebook_environment",
    "is_notebook",
    "notebook_job_event",
    "notebook_privacy",
]
