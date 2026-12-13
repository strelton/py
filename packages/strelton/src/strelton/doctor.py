import os
import platform
import sys
import sysconfig
import threading
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Optional

from . import __version__
from .config import Config
from .process import process_identity

_FRAMEWORKS = (
    "django",
    "flask",
    "fastapi",
    "starlette",
    "litestar",
    "quart",
    "sanic",
    "falcon",
    "bottle",
    "pyramid",
    "tornado",
    "aiohttp",
    "celery",
    "rq",
    "dramatiq",
    "huey",
    "arq",
    "sqlalchemy",
    "psycopg",
    "psycopg2",
    "asyncpg",
    "redis",
    "pymongo",
)

_CONFLICTS = (
    "sentry_sdk",
    "ddtrace",
    "elasticapm",
    "newrelic",
    "opentelemetry",
)


def run_doctor(
    config: Optional[Config] = None,
    env: Optional[Mapping[str, str]] = None,
) -> dict[str, Any]:
    values = dict(os.environ if env is None else env)
    active = config or Config.from_environment(values)
    checks: dict[str, Any] = {
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "sdk_version": __version__,
        "free_threaded": _free_threaded(),
        "import_gate": "strelton.transport" not in sys.modules,
        "threads": {
            "available": True,
            "active": threading.active_count(),
        },
        "fork": {
            "available": hasattr(os, "fork"),
            "at_fork": hasattr(os, "register_at_fork"),
        },
        "frameworks": [name for name in _FRAMEWORKS if name in sys.modules],
        "conflicting_libraries": [
            name for name in _CONFLICTS if name in sys.modules
        ],
        "duplicate_sdk": _duplicate_sdk(),
        "outdated_sdk": _outdated_sdk(values),
        "process_model": process_identity().model,
        "proxy": {
            "http": bool(values.get("HTTP_PROXY") or values.get("http_proxy")),
            "https": bool(values.get("HTTPS_PROXY") or values.get("https_proxy")),
        },
        "tls_inspection": "not_measured",
        "clock_skew": "not_measured",
        "locals": {
            "enabled": _truthy(values.get("STRELTON_ALLOW_LOCALS")),
            "allowlist": [],
        },
        "source_context": {
            "enabled": _truthy(values.get("STRELTON_ALLOW_SOURCE_CONTEXT")),
        },
        "queue_dir": {},
    }
    try:
        checks["config"] = active.redacted()
        checks["dsn_present"] = active.connection is not None
        if active.connection is not None:
            checks["key_fingerprint"] = active.connection.redacted()[
                "key_fingerprint"
            ]
        if active.queue_dir:
            queue = Path(active.queue_dir)
            queue.mkdir(parents=True, exist_ok=True)
            checks["queue_dir"] = {
                "writable": os.access(queue, os.W_OK),
                "mode": oct(queue.stat().st_mode & 0o777),
            }
    except Exception as exc:
        checks["config_error"] = type(exc).__name__

    issues = []
    if checks["import_gate"] is not True:
        issues.append("transport imported before init")
    if checks.get("dsn_present") is not True:
        issues.append("no DSN configured")
    if "config_error" in checks:
        issues.append(f"config error: {checks['config_error']}")
    if checks["duplicate_sdk"]:
        issues.append("multiple strelton package copies")
    if checks["queue_dir"] and not checks["queue_dir"].get("writable"):
        issues.append("queue directory is not writable")
    return {
        "ok": not issues,
        "issues": issues,
        "checks": checks,
    }


def _duplicate_sdk() -> list[str]:
    module = sys.modules.get("strelton")
    if module is None:
        return []
    current = Path(getattr(module, "__file__", "")).resolve()
    found = []
    for entry in sys.path:
        candidate = Path(entry or ".") / "strelton" / "__init__.py"
        if not candidate.is_file():
            continue
        resolved = candidate.resolve()
        if resolved != current:
            found.append(str(resolved))
    return sorted(set(found))


def _outdated_sdk(env: Mapping[str, str]) -> str:
    latest = env.get("STRELTON_LATEST_VERSION", "").strip()
    if not latest:
        return "not_checked"
    return "outdated" if _version_tuple(__version__) < _version_tuple(latest) else "current"


def _version_tuple(value: str) -> tuple[int, ...]:
    parts = []
    for piece in value.split("."):
        digits = "".join(char for char in piece if char.isdigit())
        parts.append(int(digits or 0))
    return tuple(parts)


def _free_threaded() -> bool:
    probe = getattr(sys, "_is_gil_enabled", None)
    if callable(probe):
        try:
            return probe() is False
        except Exception:
            return False
    return bool(sysconfig.get_config_var("Py_GIL_DISABLED"))


def _truthy(value: Optional[str]) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


__all__ = ["run_doctor"]
