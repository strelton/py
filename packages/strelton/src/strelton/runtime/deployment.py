import os
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from strelton.core.environment import detect

_MAX_TEXT = 200
_METADATA_KEYS = (
    "AWS_REGION",
    "AWS_DEFAULT_REGION",
    "AWS_LAMBDA_FUNCTION_NAME",
    "AWS_LAMBDA_FUNCTION_VERSION",
    "VERCEL_URL",
    "VERCEL_ENV",
    "NETLIFY_CONTEXT",
    "FLY_APP_NAME",
    "FLY_REGION",
    "RAILWAY_ENVIRONMENT",
    "RAILWAY_PROJECT_ID",
    "RENDER_SERVICE_ID",
    "RENDER_EXTERNAL_HOSTNAME",
    "DYNO",
    "HEROKU_APP_NAME",
    "K_SERVICE",
    "K_REVISION",
    "MODAL_TASK_ID",
    "MODAL_APP_ID",
)


@dataclass(frozen=True)
class Deployment:
    name: str
    runtime: str
    environment: str
    release: str
    serverless: bool
    flush: str
    frozen: bool
    frozen_kind: str
    metadata: dict[str, str] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "runtime": self.runtime,
            "environment": self.environment,
            "release": self.release,
            "serverless": self.serverless,
            "flush": self.flush,
            "frozen": self.frozen,
            "frozen_kind": self.frozen_kind,
            "metadata": dict(self.metadata),
        }


def detect_deployment(
    env: Optional[Mapping[str, str]] = None,
    *,
    frozen: Optional[bool] = None,
    executable: Optional[str] = None,
) -> Deployment:
    values = dict(os.environ if env is None else env)
    detection = detect(values)
    frozen_value, frozen_kind = _frozen_state(frozen, executable)
    name, runtime, serverless, flush = _platform(values)
    return Deployment(
        name=name,
        runtime=runtime,
        environment=detection.environment,
        release=detection.release,
        serverless=serverless,
        flush=flush,
        frozen=frozen_value,
        frozen_kind=frozen_kind,
        metadata=_metadata(values),
    )


def deployment_event(
    deployment: Optional[Deployment] = None,
    *,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> dict[str, Any]:
    current = detect_deployment() if deployment is None else deployment
    event = {"type": "deployment", **current.as_dict()}
    if handler is not None:
        handler(event)
    return event


def flush_deployment(timeout: Optional[float] = 2.0) -> bool:
    import strelton

    try:
        return bool(strelton.flush(timeout))
    except Exception:
        return False


def is_serverless(env: Optional[Mapping[str, str]] = None) -> bool:
    return detect_deployment(env).serverless


def is_frozen() -> bool:
    return _frozen_state(None, None)[0]


def _platform(values: Mapping[str, str]) -> tuple[str, str, bool, str]:
    if _has(values, "AWS_LAMBDA_FUNCTION_NAME", "AWS_LAMBDA_RUNTIME_API"):
        return "aws-lambda", "aws", True, "invocation"
    if _has(values, "FUNCTIONS_WORKER_RUNTIME", "AzureWebJobsStorage"):
        return "azure-functions", "azure", True, "invocation"
    if _has(values, "VERCEL", "VERCEL_ENV"):
        return "vercel", "vercel", True, "request"
    if _has(values, "NETLIFY", "NETLIFY_CONTEXT"):
        return "netlify", "netlify", True, "request"
    if _has(values, "MODAL_TASK_ID", "MODAL_APP_ID"):
        return "modal", "modal", True, "request"
    if _has(values, "K_SERVICE", "K_REVISION"):
        return "cloud-run", "gcp", True, "request"
    if _has(values, "FLY_APP_NAME", "FLY_MACHINE_ID"):
        return "fly", "fly", False, "process"
    if _has(values, "RAILWAY_ENVIRONMENT", "RAILWAY_PROJECT_ID"):
        return "railway", "railway", False, "process"
    if _has(values, "RENDER", "RENDER_SERVICE_ID"):
        return "render", "render", False, "process"
    if _has(values, "DYNO", "HEROKU_APP_NAME"):
        return "heroku", "heroku", False, "process"
    if _has(values, "KUBERNETES_SERVICE_HOST"):
        return "kubernetes", "kubernetes", False, "process"
    if _has(values, "GITHUB_ACTIONS"):
        return "github-actions", "ci", False, "process"
    if Path("/.dockerenv").exists():
        return "docker", "docker", False, "process"
    return "local", "python", False, "atexit"


def _frozen_state(
    frozen: Optional[bool],
    executable: Optional[str],
) -> tuple[bool, str]:
    if frozen is not None:
        return frozen, "explicit" if frozen else ""
    kind = ""
    if getattr(sys, "frozen", False):
        kind = "pyinstaller" if hasattr(sys, "_MEIPASS") else "frozen"
    elif hasattr(sys, "__compiled__"):
        kind = "nuitka"
    elif hasattr(sys, "_MEIPASS"):
        kind = "pyinstaller"
    elif os.environ.get("BRIEFCASE_APP_NAME"):
        kind = "briefcase"
    else:
        name = Path(executable or sys.executable).name.lower()
        if name.endswith(".exe") and "python" not in name:
            kind = "packaged"
    return bool(kind), kind


def _metadata(values: Mapping[str, str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for key in _METADATA_KEYS:
        value = str(values.get(key, "")).strip()
        if value:
            result[key] = value[:_MAX_TEXT]
    return result


def _has(values: Mapping[str, str], *keys: str) -> bool:
    return any(str(values.get(key, "")).strip() for key in keys)


__all__ = [
    "Deployment",
    "deployment_event",
    "detect_deployment",
    "flush_deployment",
    "is_frozen",
    "is_serverless",
]
