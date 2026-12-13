import functools
import sys
import time
import uuid
from collections.abc import Awaitable, Callable
from typing import Any, Optional

from .scopes import isolation
from .stack import capture_exception
from .tracing import continue_trace, start_transaction, tracing_enabled
from .web import ASGIMiddleware, WSGIMiddleware

ASGI_FRAMEWORKS = ("litestar", "quart", "sanic")
WSGI_FRAMEWORKS = ("falcon", "bottle", "pyramid")
NATIVE_FRAMEWORKS = ("aiohttp", "tornado")
SUPPORTED_FRAMEWORKS = ASGI_FRAMEWORKS + WSGI_FRAMEWORKS + NATIVE_FRAMEWORKS


def detect_framework(modules: Optional[list[str]] = None) -> Optional[str]:
    loaded = set(modules if modules is not None else sys.modules)
    for name in SUPPORTED_FRAMEWORKS:
        if name in loaded:
            return name
    return None


def instrument_framework(
    app: Any,
    framework: str,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
) -> Any:
    name = framework.lower()
    if name in ASGI_FRAMEWORKS:
        return ASGIMiddleware(
            app,
            handler=handler,
            framework=name,
            tracing=tracing,
        )
    if name in WSGI_FRAMEWORKS:
        return WSGIMiddleware(
            app,
            handler=handler,
            framework=name,
            tracing=tracing,
        )
    if name == "aiohttp":
        return aiohttp_middleware(handler=handler, tracing=tracing)
    if name == "tornado":
        return tornado_middleware(app, handler=handler, tracing=tracing)
    raise ValueError(f"unsupported framework: {framework}")


def aiohttp_middleware(
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
) -> Callable[..., Awaitable[Any]]:
    async def middleware(request: Any, next_handler: Callable[..., Awaitable[Any]]) -> Any:
        started = time.perf_counter()
        request_id = uuid.uuid4().hex
        method = str(getattr(request, "method", ""))
        path = str(getattr(request, "path", ""))
        event = _event("aiohttp", request_id, method, path)
        span = _start_span(event, tracing, _headers(request))
        try:
            with isolation(request_id=request_id, http_method=method, http_path=path):
                response = await next_handler(request)
            event["status"] = int(getattr(response, "status", 0) or 0)
            return response
        except BaseException as exc:
            event["exception"] = capture_exception(exc)
            if span is not None:
                span.set_status("error", type(exc).__name__)
            raise
        finally:
            _finish(event, span, started, handler)

    return middleware


def tornado_middleware(
    function: Callable[..., Awaitable[Any]],
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
) -> Callable[..., Awaitable[Any]]:
    @functools.wraps(function)
    async def wrapper(request_handler: Any, *args: Any, **kwargs: Any) -> Any:
        started = time.perf_counter()
        request_id = uuid.uuid4().hex
        request = getattr(request_handler, "request", None)
        method = str(getattr(request, "method", ""))
        path = str(getattr(request, "path", ""))
        event = _event("tornado", request_id, method, path)
        span = _start_span(event, tracing, _headers(request))
        try:
            with isolation(request_id=request_id, http_method=method, http_path=path):
                return await function(request_handler, *args, **kwargs)
        except BaseException as exc:
            event["exception"] = capture_exception(exc)
            if span is not None:
                span.set_status("error", type(exc).__name__)
            raise
        finally:
            _finish(event, span, started, handler)

    return wrapper


def _event(framework: str, request_id: str, method: str, path: str) -> dict[str, Any]:
    return {
        "type": "request",
        "framework": framework,
        "request_id": request_id,
        "method": method,
        "path": path,
        "status": 0,
        "duration_ms": 0.0,
    }


def _start_span(
    event: dict[str, Any],
    tracing: Optional[bool],
    headers: dict[str, str],
) -> Any:
    use_tracing = tracing_enabled() if tracing is None else tracing
    if not use_tracing:
        return None
    span = start_transaction(
        f"{event['method']} {event['path']}",
        op="http.server",
        attributes={
            "http.method": event["method"],
            "http.path": event["path"],
        },
        trace_context=continue_trace(headers),
    )
    span.__enter__()
    return span


def _finish(
    event: dict[str, Any],
    span: Any,
    started: float,
    handler: Optional[Callable[[dict[str, Any]], None]],
) -> None:
    event["duration_ms"] = round((time.perf_counter() - started) * 1000.0, 3)
    if span is not None:
        span.set_attribute("http.status_code", event["status"])
        if event["status"] >= 500:
            span.set_status("error", f"HTTP {event['status']}")
        elif event["status"]:
            span.set_status("ok")
        span.finish()
    if handler is not None:
        try:
            handler(event)
        except Exception:
            return


def _headers(request: Any) -> dict[str, str]:
    headers = getattr(request, "headers", None)
    if not headers:
        return {}
    try:
        return {str(key).lower(): str(value) for key, value in headers.items()}
    except Exception:
        return {}


__all__ = [
    "ASGI_FRAMEWORKS",
    "NATIVE_FRAMEWORKS",
    "SUPPORTED_FRAMEWORKS",
    "WSGI_FRAMEWORKS",
    "aiohttp_middleware",
    "detect_framework",
    "instrument_framework",
    "tornado_middleware",
]
