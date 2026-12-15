from __future__ import annotations

import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Optional, cast

from strelton.observability.tracing import (
    continue_trace,
    current_span,
    propagation_headers,
    start_transaction,
    tracing_enabled,
)


class CeleryError(ValueError):
    pass


@dataclass
class CeleryTaskState:
    task_id: str
    name: str
    started: float
    span: Any = None
    attempts: int = 0


@dataclass
class CeleryInstrumentation:
    handler: Optional[Callable[[dict[str, Any]], None]] = None
    tracing: Optional[bool] = None
    _active: dict[str, CeleryTaskState] = field(
        default_factory=dict,
        init=False,
        repr=False,
    )
    _lock: threading.Lock = field(
        default_factory=threading.Lock,
        init=False,
        repr=False,
    )

    def before(
        self,
        task: Any,
        task_id: str,
        *,
        attempts: int = 0,
    ) -> CeleryTaskState:
        name = str(getattr(task, "name", "") or "celery.task")
        headers = _headers(task)
        use_tracing = tracing_enabled() if self.tracing is None else self.tracing
        span = None
        if use_tracing:
            span = start_transaction(
                f"celery {name}",
                op="queue.process",
                attributes={
                    "messaging.system": "celery",
                    "messaging.destination.name": _queue(task),
                    "celery.task_id": task_id,
                    "celery.retries": int(attempts),
                },
                trace_context=continue_trace(headers),
            )
            span.__enter__()
        state = CeleryTaskState(task_id, name, time.perf_counter(), span, int(attempts))
        with self._lock:
            self._active[task_id] = state
        return state

    def after(
        self,
        task: Any,
        task_id: str,
        *,
        state_name: str = "ok",
        error: Optional[BaseException] = None,
    ) -> None:
        with self._lock:
            state = self._active.pop(task_id, None)
        if state is None:
            return
        failed_state = state_name.upper() in {"FAILURE", "REVOKED"}
        failed = error is not None or failed_state
        status = "error" if failed else "ok"
        if state.span is not None:
            if failed:
                state.span.set_status(
                    "error",
                    type(error).__name__ if error is not None else "TaskFailure",
                )
            else:
                state.span.set_status("ok")
            state.span.finish()
        event: dict[str, Any] = {
            "type": "task",
            "framework": "celery",
            "task_id": task_id,
            "task_name": state.name,
            "queue": _queue(task),
            "status": status,
            "state": state_name,
            "retries": state.attempts,
            "duration_ms": round((time.perf_counter() - state.started) * 1000.0, 3),
        }
        if failed:
            event["error_type"] = (
                type(error).__name__ if error is not None else "TaskFailure"
            )
        if state.span is not None:
            event["trace_id"] = state.span.trace_id
            event["span_id"] = state.span.span_id
            event["parent_span_id"] = state.span.parent_span_id
        if self.handler is not None:
            try:
                self.handler(event)
            except Exception:
                return


def instrument_celery_task(
    task: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
) -> Any:
    return _wrap_task(task, CeleryInstrumentation(handler=handler, tracing=tracing))


def instrument_celery(
    app: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
) -> CeleryInstrumentation:
    existing = getattr(app, "_strelton_instrumentation", None)
    if existing is not None:
        return cast(CeleryInstrumentation, existing)
    instrumentation = CeleryInstrumentation(handler=handler, tracing=tracing)
    tasks = getattr(app, "tasks", {})
    for task in tasks.values():
        if not getattr(task, "_strelton_instrumented", False):
            _wrap_task(task, instrumentation)
    app._strelton_instrumentation = instrumentation
    return instrumentation


def _wrap_task(task: Any, instrumentation: CeleryInstrumentation) -> Any:
    original = task.run

    def run(*args: Any, **kwargs: Any) -> Any:
        task_id = str(getattr(task.request, "id", "") or "local")
        instrumentation.before(
            task,
            task_id,
            attempts=int(getattr(task.request, "retries", 0) or 0),
        )
        try:
            result = original(*args, **kwargs)
        except BaseException as exc:
            instrumentation.after(task, task_id, error=exc)
            raise
        instrumentation.after(task, task_id, state_name="success")
        return result

    task.run = run
    _patch_apply_async(task)
    task._strelton_instrumented = True
    return task


def _patch_apply_async(task: Any) -> None:
    original = getattr(task, "apply_async", None)
    if not callable(original) or getattr(original, "_strelton_patched", False):
        return

    def apply_async(*args: Any, **kwargs: Any) -> Any:
        span = current_span()
        headers = kwargs.get("headers")
        if span is not None and (headers is None or isinstance(headers, Mapping)):
            kwargs["headers"] = _inject_headers(headers, span)
        return original(*args, **kwargs)

    apply_async.__dict__["_strelton_patched"] = True
    task.apply_async = apply_async


def _inject_headers(headers: Any, span: Any) -> dict[str, Any]:
    merged = dict(headers or {})
    propagation = propagation_headers(span)
    existing = str(merged.get("baggage", ""))
    if existing and "baggage" in propagation:
        kept = [
            item.strip()
            for item in existing.split(",")
            if item.strip() and not _baggage_key(item).startswith("sentry-")
        ]
        if kept:
            propagation["baggage"] = ",".join([*kept, propagation["baggage"]])
    merged.update(propagation)
    return merged


def _baggage_key(item: str) -> str:
    return item.partition("=")[0].strip().lower()


def _headers(task: Any) -> Mapping[str, Any]:
    request = getattr(task, "request", None)
    headers = getattr(request, "headers", None)
    return headers if isinstance(headers, Mapping) else {}


def _queue(task: Any) -> str:
    request = getattr(task, "request", None)
    delivery = getattr(request, "delivery_info", None)
    if isinstance(delivery, Mapping):
        return str(delivery.get("routing_key", ""))
    return ""


__all__ = [
    "CeleryError",
    "CeleryInstrumentation",
    "CeleryTaskState",
    "instrument_celery",
    "instrument_celery_task",
]
