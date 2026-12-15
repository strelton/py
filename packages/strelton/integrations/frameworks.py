from __future__ import annotations

import asyncio
import functools
import sys
import time
import uuid
from collections.abc import Awaitable, Callable
from typing import Any, Optional

from strelton.core.scopes import isolation
from strelton.core.stack import capture_exception
from strelton.observability.tracing import continue_trace, start_transaction, tracing_enabled

from .web import ASGIMiddleware, WSGIMiddleware

CORE_WSGI_FRAMEWORKS = ("django", "flask")
CORE_ASGI_FRAMEWORKS = ("fastapi", "starlette")
CORE_FRAMEWORKS = CORE_WSGI_FRAMEWORKS + CORE_ASGI_FRAMEWORKS
ASGI_FRAMEWORKS = ("litestar", "quart", "blacksheep", "robyn", "reflex")
WSGI_FRAMEWORKS = ("falcon", "bottle", "pyramid", "cherrypy", "hug")
NATIVE_FRAMEWORKS = ("aiohttp", "sanic", "tornado")
SUPPORTED_FRAMEWORKS = (
    CORE_FRAMEWORKS
    + ASGI_FRAMEWORKS
    + WSGI_FRAMEWORKS
    + NATIVE_FRAMEWORKS
)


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
    slow_ms: float = 500.0,
) -> Any:
    name = framework.lower()
    if name == "sanic":
        return sanic_instrument(app, handler=handler, tracing=tracing)
    if name in CORE_WSGI_FRAMEWORKS:
        return WSGIMiddleware(
            app,
            handler=handler,
            framework=name,
            tracing=tracing,
            slow_ms=slow_ms,
        )
    if name in CORE_ASGI_FRAMEWORKS:
        return ASGIMiddleware(
            app,
            handler=handler,
            framework=name,
            tracing=tracing,
            slow_ms=slow_ms,
        )
    if name in ASGI_FRAMEWORKS:
        return ASGIMiddleware(
            app,
            handler=handler,
            framework=name,
            tracing=tracing,
            slow_ms=slow_ms,
        )
    if name in WSGI_FRAMEWORKS:
        return WSGIMiddleware(
            app,
            handler=handler,
            framework=name,
            tracing=tracing,
            slow_ms=slow_ms,
        )
    if name == "aiohttp":
        return aiohttp_middleware(handler=handler, tracing=tracing)
    if name == "tornado":
        return tornado_middleware(app, handler=handler, tracing=tracing)
    raise ValueError(f"unsupported framework: {framework}")


def django_instrument(
    app: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
) -> Any:
    return WSGIMiddleware(app, handler=handler, framework="django", tracing=tracing)


def flask_instrument(
    app: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
) -> Any:
    return WSGIMiddleware(app, handler=handler, framework="flask", tracing=tracing)


def fastapi_instrument(
    app: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
) -> Any:
    return ASGIMiddleware(app, handler=handler, framework="fastapi", tracing=tracing)


def starlette_instrument(
    app: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
) -> Any:
    return ASGIMiddleware(app, handler=handler, framework="starlette", tracing=tracing)


def aiohttp_middleware(
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
) -> Callable[..., Awaitable[Any]]:
    on_event = handler

    async def middleware(
        request: Any,
        handler: Callable[..., Awaitable[Any]],
    ) -> Any:
        started = time.perf_counter()
        request_id = uuid.uuid4().hex
        method = str(getattr(request, "method", ""))
        path = str(getattr(request, "path", ""))
        event = _event("aiohttp", request_id, method, path)
        span = _start_span(event, tracing, _headers(request))
        try:
            with isolation(request_id=request_id, http_method=method, http_path=path):
                response = await handler(request)
            event["status"] = _response_status(response)
            return response
        except BaseException as exc:
            if not _clean_exit(exc):
                event["exception"] = capture_exception(exc)
                if span is not None:
                    span.set_status("error", type(exc).__name__)
            raise
        finally:
            _finish(event, span, started, on_event)

    return middleware


def sanic_middleware(
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
) -> tuple[Callable[..., Awaitable[Any]], Callable[..., Awaitable[Any]]]:
    async def request_middleware(request: Any) -> None:
        started = time.perf_counter()
        request_id = uuid.uuid4().hex
        method = str(getattr(request, "method", ""))
        path = str(getattr(request, "path", ""))
        event = _event("sanic", request_id, method, path)
        span = _start_span(event, tracing, _headers(request))
        request.ctx.strelton_request = (event, span, started)
        return None

    async def response_middleware(request: Any, response: Any) -> Any:
        data = getattr(request.ctx, "strelton_request", None)
        if data is None:
            return response
        event, span, started = data
        event["status"] = _response_status(response)
        _finish(event, span, started, handler)
        return response

    return request_middleware, response_middleware


def sanic_instrument(
    app: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
) -> Any:
    request_middleware, response_middleware = sanic_middleware(
        handler=handler,
        tracing=tracing,
    )
    app.register_middleware(request_middleware, "request")
    app.register_middleware(response_middleware, "response")
    return app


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
            if not _clean_exit(exc):
                event["exception"] = capture_exception(exc)
                if span is not None:
                    span.set_status("error", type(exc).__name__)
            raise
        finally:
            _finish(event, span, started, handler)

    return wrapper


def _clean_exit(exc: BaseException) -> bool:
    if isinstance(exc, (KeyboardInterrupt, GeneratorExit, asyncio.CancelledError)):
        return True
    return isinstance(exc, SystemExit) and exc.code in (None, 0)


def _response_status(response: Any) -> int:
    value = getattr(response, "status", 0) or 0
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    try:
        return int(str(value).split(" ", 1)[0])
    except (TypeError, ValueError, IndexError):
        return 0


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
        span.set_attribute("http.response.status_code", event["status"])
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


def litestar_instrument(
    app: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
    slow_ms: float = 500.0,
) -> Any:
    return ASGIMiddleware(
        app,
        handler=handler,
        framework="litestar",
        tracing=tracing,
        slow_ms=slow_ms,
    )


def quart_instrument(
    app: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
    slow_ms: float = 500.0,
) -> Any:
    return ASGIMiddleware(
        app,
        handler=handler,
        framework="quart",
        tracing=tracing,
        slow_ms=slow_ms,
    )


def blacksheep_instrument(
    app: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
    slow_ms: float = 500.0,
) -> Any:
    return ASGIMiddleware(
        app,
        handler=handler,
        framework="blacksheep",
        tracing=tracing,
        slow_ms=slow_ms,
    )


def robyn_instrument(
    app: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
    slow_ms: float = 500.0,
) -> Any:
    return ASGIMiddleware(
        app,
        handler=handler,
        framework="robyn",
        tracing=tracing,
        slow_ms=slow_ms,
    )


def reflex_instrument(
    app: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
    slow_ms: float = 500.0,
) -> Any:
    return ASGIMiddleware(
        app,
        handler=handler,
        framework="reflex",
        tracing=tracing,
        slow_ms=slow_ms,
    )


def falcon_instrument(
    app: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
    slow_ms: float = 500.0,
) -> Any:
    return WSGIMiddleware(
        app,
        handler=handler,
        framework="falcon",
        tracing=tracing,
        slow_ms=slow_ms,
    )


def pyramid_instrument(
    app: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
    slow_ms: float = 500.0,
) -> Any:
    return WSGIMiddleware(
        app,
        handler=handler,
        framework="pyramid",
        tracing=tracing,
        slow_ms=slow_ms,
    )


def bottle_instrument(
    app: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
    slow_ms: float = 500.0,
) -> Any:
    return WSGIMiddleware(
        app,
        handler=handler,
        framework="bottle",
        tracing=tracing,
        slow_ms=slow_ms,
    )


def cherrypy_instrument(
    app: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
    slow_ms: float = 500.0,
) -> Any:
    return WSGIMiddleware(
        app,
        handler=handler,
        framework="cherrypy",
        tracing=tracing,
        slow_ms=slow_ms,
    )


def hug_instrument(
    app: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
    slow_ms: float = 500.0,
) -> Any:
    return WSGIMiddleware(
        app,
        handler=handler,
        framework="hug",
        tracing=tracing,
        slow_ms=slow_ms,
    )


__all__ = [
    "ASGI_FRAMEWORKS",
    "CORE_ASGI_FRAMEWORKS",
    "CORE_FRAMEWORKS",
    "CORE_WSGI_FRAMEWORKS",
    "NATIVE_FRAMEWORKS",
    "SUPPORTED_FRAMEWORKS",
    "WSGI_FRAMEWORKS",
    "aiohttp_middleware",
    "blacksheep_instrument",
    "bottle_instrument",
    "cherrypy_instrument",
    "detect_framework",
    "django_instrument",
    "falcon_instrument",
    "fastapi_instrument",
    "flask_instrument",
    "hug_instrument",
    "instrument_framework",
    "litestar_instrument",
    "pyramid_instrument",
    "quart_instrument",
    "reflex_instrument",
    "robyn_instrument",
    "sanic_instrument",
    "sanic_middleware",
    "starlette_instrument",
    "tornado_middleware",
]
