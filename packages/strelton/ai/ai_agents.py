from __future__ import annotations

import contextlib
import functools
import inspect
import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from strelton.observability.tracing import start_span

_current_run: ContextVar[Optional[AgentRun]] = ContextVar(
    "strelton_agent_run", default=None
)


@dataclass
class AgentRun:
    name: str
    run_id: str
    steps: list[dict[str, Any]] = field(default_factory=list)
    status: str = "ok"

    def record(self, kind: str, name: str, duration_ms: float, status: str = "ok") -> None:
        self.steps.append(
            {
                "kind": str(kind),
                "name": str(name),
                "duration_ms": round(max(0.0, float(duration_ms)), 3),
                "status": str(status),
            }
        )
        if status == "error":
            self.status = "error"


def _emit(
    handler: Optional[Callable[[dict[str, Any]], Any]],
    event: dict[str, Any],
) -> None:
    if handler is not None:
        with contextlib.suppress(Exception):
            handler(event)


@contextmanager
def agent_run(
    name: str,
    *,
    run_id: str = "",
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> Iterator[AgentRun]:
    run = AgentRun(str(name), str(run_id or name))
    span = start_span(f"agent {name}", op="ai.agent")
    started = time.perf_counter()
    token = _current_run.set(run)
    error: Optional[BaseException] = None
    try:
        with span:
            try:
                yield run
            except BaseException as exc:
                error = exc
                run.status = "error"
                raise
            span.set_attribute("agent.name", run.name)
            span.set_attribute("agent.run_id", run.run_id)
            span.set_attribute("agent.steps", len(run.steps))
            if run.status == "error":
                span.set_status("error")
    finally:
        _current_run.reset(token)
        event = {
            "type": "agent",
            "kind": "run",
            "name": run.name,
            "run_id": run.run_id,
            "status": run.status,
            "steps": list(run.steps),
            "duration_ms": round((time.perf_counter() - started) * 1000.0, 3),
        }
        if error is not None:
            event["error_type"] = type(error).__name__
        _emit(handler, event)


def instrument_agent_step(
    func: Callable[..., Any],
    *,
    kind: str,
    name: Optional[str] = None,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    run: Optional[AgentRun] = None,
) -> Callable[..., Any]:
    step_name = name or str(getattr(func, "__name__", kind))
    if inspect.iscoroutinefunction(func):

        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            started = time.perf_counter()
            span = start_span(f"agent {kind} {step_name}", op=f"ai.{kind}")
            with span:
                span.set_attribute("agent.kind", kind)
                span.set_attribute("agent.step", step_name)
                try:
                    result = await func(*args, **kwargs)
                except Exception as exc:
                    span.set_status("error", type(exc).__name__)
                    _record(run, kind, step_name, started, "error", handler, exc)
                    raise
                _record(run, kind, step_name, started, "ok", handler)
                return result

        return async_wrapper

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        started = time.perf_counter()
        span = start_span(f"agent {kind} {step_name}", op=f"ai.{kind}")
        with span:
            span.set_attribute("agent.kind", kind)
            span.set_attribute("agent.step", step_name)
            try:
                result = func(*args, **kwargs)
            except Exception as exc:
                span.set_status("error", type(exc).__name__)
                _record(run, kind, step_name, started, "error", handler, exc)
                raise
            _record(run, kind, step_name, started, "ok", handler)
            return result

    return wrapper


def _record(
    run: Optional[AgentRun],
    kind: str,
    name: str,
    started: float,
    status: str,
    handler: Optional[Callable[[dict[str, Any]], Any]],
    error: Optional[BaseException] = None,
) -> None:
    duration_ms = (time.perf_counter() - started) * 1000.0
    active = run if run is not None else _current_run.get()
    if active is not None:
        active.record(kind, name, duration_ms, status)
    _emit(
        handler,
        {
            "type": "agent",
            "kind": kind,
            "name": name,
            "duration_ms": round(duration_ms, 3),
            "status": status,
            "error_type": type(error).__name__ if error is not None else None,
        },
    )


def agent_step(kind: str, **kwargs: Any) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    return lambda func: instrument_agent_step(func, kind=kind, **kwargs)


def tool(func: Callable[..., Any], **kwargs: Any) -> Callable[..., Any]:
    return instrument_agent_step(func, kind="tool", **kwargs)


def retriever(func: Callable[..., Any], **kwargs: Any) -> Callable[..., Any]:
    return instrument_agent_step(func, kind="retriever", **kwargs)


def chain(func: Callable[..., Any], **kwargs: Any) -> Callable[..., Any]:
    return instrument_agent_step(func, kind="chain", **kwargs)


__all__ = [
    "AgentRun",
    "agent_run",
    "agent_step",
    "chain",
    "instrument_agent_step",
    "retriever",
    "tool",
]
