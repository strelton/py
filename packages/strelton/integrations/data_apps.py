from __future__ import annotations

import functools
import inspect
import time
from typing import Any, Callable, Optional

from strelton.observability.tracing import start_span


def instrument_data_app(
    kind: str,
    name: Optional[str] = None,
    *,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    def decorate(func: Callable[..., Any]) -> Callable[..., Any]:
        app_name = name or str(getattr(func, "__name__", "app"))

        def emit(started: float, error: Optional[BaseException] = None) -> None:
            if handler is None:
                return
            handler(
                {
                    "type": "data_app",
                    "kind": kind,
                    "app": app_name,
                    "duration_ms": round((time.perf_counter() - started) * 1000.0, 3),
                    "status": "error" if error is not None else "ok",
                    "error_type": type(error).__name__ if error is not None else None,
                }
            )

        if inspect.iscoroutinefunction(func):

            @functools.wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                started = time.perf_counter()
                span = start_span(f"data_app {kind} {app_name}", op="data_app")
                with span:
                    span.set_attribute("data_app.kind", kind)
                    span.set_attribute("data_app.name", app_name)
                    try:
                        result = await func(*args, **kwargs)
                    except Exception as exc:
                        span.set_status("error", type(exc).__name__)
                        emit(started, exc)
                        raise
                    emit(started)
                    return result

            return async_wrapper

        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            started = time.perf_counter()
            span = start_span(f"data_app {kind} {app_name}", op="data_app")
            with span:
                span.set_attribute("data_app.kind", kind)
                span.set_attribute("data_app.name", app_name)
                try:
                    result = func(*args, **kwargs)
                except Exception as exc:
                    span.set_status("error", type(exc).__name__)
                    emit(started, exc)
                    raise
                emit(started)
                return result

        return wrapper

    return decorate


def streamlit_app(
    name: Optional[str] = None, **kwargs: Any
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    return instrument_data_app("streamlit", name, **kwargs)


def gradio_app(
    name: Optional[str] = None, **kwargs: Any
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    return instrument_data_app("gradio", name, **kwargs)


def dash_app(
    name: Optional[str] = None, **kwargs: Any
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    return instrument_data_app("dash", name, **kwargs)


def panel_app(
    name: Optional[str] = None, **kwargs: Any
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    return instrument_data_app("panel", name, **kwargs)


def nicegui_app(
    name: Optional[str] = None, **kwargs: Any
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    return instrument_data_app("nicegui", name, **kwargs)


def reflex_app(
    name: Optional[str] = None, **kwargs: Any
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    return instrument_data_app("reflex", name, **kwargs)


def shiny_app(
    name: Optional[str] = None, **kwargs: Any
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    return instrument_data_app("shiny", name, **kwargs)


__all__ = [
    "dash_app",
    "gradio_app",
    "instrument_data_app",
    "nicegui_app",
    "panel_app",
    "reflex_app",
    "shiny_app",
    "streamlit_app",
]
