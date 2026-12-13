import functools
import inspect
import time
from dataclasses import dataclass
from typing import Any, Callable, Optional

from .tracing import start_span


@dataclass(frozen=True)
class Freshness:
    name: str
    last_success: float
    now: float
    expected_interval_seconds: float

    @property
    def lag_seconds(self) -> float:
        return max(0.0, self.now - self.last_success)

    @property
    def stale(self) -> bool:
        return self.lag_seconds > self.expected_interval_seconds


def freshness(
    name: str,
    last_success: float,
    expected_interval_seconds: float,
    *,
    now: Optional[float] = None,
) -> dict[str, Any]:
    current = time.time() if now is None else now
    item = Freshness(name, last_success, current, expected_interval_seconds)
    return {
        "type": "orchestration.freshness",
        "name": name,
        "lag_seconds": round(item.lag_seconds, 3),
        "expected_interval_seconds": expected_interval_seconds,
        "stale": item.stale,
    }


def instrument_orchestrator(
    kind: str,
    task_name: Optional[str] = None,
    *,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    attributes: Optional[dict[str, Any]] = None,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    def decorate(func: Callable[..., Any]) -> Callable[..., Any]:
        name = task_name or str(getattr(func, "__name__", "task"))
        if inspect.iscoroutinefunction(func):

            @functools.wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                started = time.perf_counter()
                span = start_span(f"{kind} {name}", op="orchestration", attributes=attributes)
                try:
                    with span:
                        result = await func(*args, **kwargs)
                    _emit(kind, name, started, "success", handler, span)
                    return result
                except Exception as exc:
                    _emit(kind, name, started, "failed", handler, span, exc)
                    raise

            return async_wrapper

        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            started = time.perf_counter()
            span = start_span(f"{kind} {name}", op="orchestration", attributes=attributes)
            try:
                with span:
                    result = func(*args, **kwargs)
                _emit(kind, name, started, "success", handler, span)
                return result
            except Exception as exc:
                _emit(kind, name, started, "failed", handler, span, exc)
                raise

        return wrapper

    return decorate


def _emit(
    kind: str,
    name: str,
    started: float,
    state: str,
    handler: Optional[Callable[[dict[str, Any]], Any]],
    span: Any,
    error: Optional[BaseException] = None,
) -> None:
    event = {
        "type": "orchestration",
        "kind": kind,
        "task": name,
        "state": state,
        "duration_ms": round((time.perf_counter() - started) * 1000.0, 3),
        "error_type": type(error).__name__ if error is not None else None,
    }
    span.set_attribute("orchestration.kind", kind)
    span.set_attribute("orchestration.task", name)
    span.set_attribute("orchestration.state", state)
    if error is not None:
        span.set_status("error", type(error).__name__)
    if handler is not None:
        handler(event)


def airflow_task(
    name: Optional[str] = None, **kwargs: Any
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    return instrument_orchestrator("airflow", name, **kwargs)


def dagster_op(
    name: Optional[str] = None, **kwargs: Any
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    return instrument_orchestrator("dagster", name, **kwargs)


def prefect_task(
    name: Optional[str] = None, **kwargs: Any
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    return instrument_orchestrator("prefect", name, **kwargs)


__all__ = [
    "Freshness",
    "airflow_task",
    "dagster_op",
    "freshness",
    "instrument_orchestrator",
    "prefect_task",
]
