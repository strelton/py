from __future__ import annotations

import importlib
import time
from typing import Any, Optional

from strelton import metrics

_FAKE_DSN = "https://bra_test_" + "f" * 24 + "@localhost/1"
_AUTO_FRAMEWORKS = frozenset(
    {"django", "flask", "fastapi", "starlette", "celery", "sqlalchemy"}
)


def _stage(name: str, ok: bool, detail: str, fix: str = "") -> dict[str, Any]:
    return {"stage": name, "ok": bool(ok), "detail": detail, "fix": fix}


def _config_stage(dsn: str) -> dict[str, Any]:
    from strelton.core.connection import parse_connection

    try:
        connection = parse_connection(dsn)
    except Exception as exc:
        return _stage(
            "config",
            False,
            f"{type(exc).__name__}: {exc}",
            "pass a valid --dsn or set STRELTON_DSN",
        )
    warnings = f" warnings={len(connection.warnings)}" if connection.warnings else ""
    return _stage(
        "config",
        True,
        (
            f"project={connection.project} origin={connection.origin} "
            f"key={connection.key_prefix} environment={connection.environment}"
            f"{warnings}"
        ),
        "",
    )


def _auto_patch_active(name: str) -> bool:
    if name == "django":
        import django.core.wsgi as django_wsgi

        return bool(getattr(django_wsgi.get_wsgi_application, "_strelton_auto", False))
    if name == "flask":
        from flask import Flask

        return bool(getattr(Flask.wsgi_app, "_strelton_auto", False))
    if name == "fastapi":
        import fastapi

        return bool(
            getattr(fastapi.FastAPI.build_middleware_stack, "_strelton_auto", False)
        )
    if name == "starlette":
        from starlette.applications import Starlette

        return bool(
            getattr(Starlette.build_middleware_stack, "_strelton_auto", False)
        )
    return False


def _framework_stage(framework: str) -> dict[str, Any]:
    from strelton.integrations.frameworks import SUPPORTED_FRAMEWORKS
    from strelton.integrations.registry import integration_status

    name = framework.lower()
    if name not in SUPPORTED_FRAMEWORKS:
        supported = ", ".join(SUPPORTED_FRAMEWORKS)
        return _stage(
            "framework",
            False,
            f"unsupported framework {framework!r}",
            f"choose one of: {supported}",
        )
    if name not in _AUTO_FRAMEWORKS:
        return _stage(
            "framework",
            False,
            f"{name} has no zero-config import hook",
            f"call strelton.instrument_framework(app, {name!r}) in your application",
        )
    status = integration_status(name)
    if not status.get("installed"):
        extra = status.get("extra") or name
        return _stage(
            "framework",
            False,
            f"{name} is not installed",
            f"pip install 'strelton[{extra}]'",
        )
    module = str(status.get("module") or name)
    try:
        importlib.import_module(module)
    except Exception as exc:
        return _stage(
            "framework",
            False,
            f"{module} import failed: {type(exc).__name__}: {exc}",
            f"fix the {name} installation, then rerun strelton verify",
        )
    current = integration_status(name)
    state = str(current.get("state") or "NOT_DETECTED")
    patched = _auto_patch_active(name)
    ok = state in {"INSTRUMENTED", "VERIFIED"} or patched
    detail = f"{name} {state.lower()}" if not patched else f"{name} auto hook installed"
    return _stage(
        "framework",
        ok,
        detail,
        "" if ok else f"run strelton init --framework {name} or initialize before importing {name}",
    )


def run_verify(
    dsn: Optional[str] = None,
    *,
    framework: Optional[str] = None,
    timeout: float = 2.0,
) -> dict[str, Any]:
    import strelton

    events: list[dict[str, Any]] = []
    dry_run = not dsn
    effective_dsn = dsn or _FAKE_DSN
    stages: list[dict[str, Any]] = []
    started = time.monotonic()
    config = _config_stage(effective_dsn)
    stages.append(config)
    if not config["ok"]:
        return _result(stages, events, started, framework)
    try:
        strelton.init(
            dsn=effective_dsn,
            dry_run=dry_run,
            handler=events.append,
            tracing=True,
            traces_sample_rate=1.0,
            environment="strelton-verify",
            release="strelton-verify",
        )
        stages.append(_stage("init", True, "SDK initialised", ""))
    except Exception as exc:
        stages.append(
            _stage(
                "init",
                False,
                f"{type(exc).__name__}: {exc}",
                "check STRELTON_DSN and run `strelton doctor`",
            )
        )
        return _result(stages, events, started, framework)

    if framework:
        stages.append(_framework_stage(framework))

    try:
        error_id = strelton.capture_exception(RuntimeError("strelton verify error"))
        stages.append(
            _stage(
                "error",
                bool(error_id),
                f"event_id={error_id}" if error_id else "no event id returned",
                "enable the framework integration or call capture_exception manually",
            )
        )
    except Exception as exc:
        stages.append(_stage("error", False, str(exc), "report this as an SDK bug"))

    try:
        message_id = strelton.capture_message("strelton verify message")
        stages.append(
            _stage(
                "message",
                bool(message_id),
                f"event_id={message_id}" if message_id else "no event id returned",
                "check before_send and sampling configuration",
            )
        )
    except Exception as exc:
        stages.append(_stage("message", False, str(exc), "report this as an SDK bug"))

    try:
        log_id = strelton.capture_log("strelton verify log", level="info")
        stages.append(
            _stage(
                "log",
                bool(log_id),
                f"event_id={log_id}" if log_id else "no event id returned",
                "enable logs with enable_logs or use capture_log",
            )
        )
    except Exception as exc:
        stages.append(_stage("log", False, str(exc), "enable the logs integration"))

    try:
        metric_id = metrics.count("strelton.verify", 1, unit="count")
        stages.append(
            _stage(
                "metric",
                bool(metric_id),
                f"event_id={metric_id}" if metric_id else "no event id returned",
                "enable metrics or call strelton.metrics.count",
            )
        )
    except Exception as exc:
        stages.append(_stage("metric", False, str(exc), "enable the metrics integration"))

    try:
        transaction = strelton.start_transaction(name="strelton verify", op="verify")
        with strelton.start_span(name="verify-span", op="function") as span:
            span.set_attribute("verify", True)
        transaction.finish()
        stages.append(_stage("trace", True, "transaction and span finished", ""))
    except Exception as exc:
        stages.append(_stage("trace", False, str(exc), "enable tracing with tracing=True"))

    flushed = strelton.flush(timeout)
    stats = strelton.stats()
    delivered = stats.get("delivered", 0)
    ok = flushed and (dry_run or delivered > 0)
    stages.append(
        _stage(
            "transport",
            ok,
            (
                f"dry_run delivered={delivered}"
                if dry_run
                else (
                    f"flushed={flushed} delivered={delivered} "
                    f"last_status={stats.get('last_status')}"
                )
            ),
            "check network access to the DSN host and run `strelton doctor`",
        )
    )
    strelton.close(min(timeout, 0.5))
    return _result(stages, events, started, framework)


def _result(
    stages: list[dict[str, Any]],
    events: list[dict[str, Any]],
    started: float,
    framework: Optional[str],
) -> dict[str, Any]:
    return {
        "ok": all(stage["ok"] for stage in stages),
        "framework": framework or "none",
        "stages": stages,
        "events": len(events),
        "elapsed_ms": round((time.monotonic() - started) * 1000.0, 2),
    }

__all__ = ["run_verify"]
