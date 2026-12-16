from __future__ import annotations

import asyncio
import contextlib
import functools
import sys
import weakref
import time
import uuid
from collections.abc import Awaitable, Callable
from typing import Any, Optional

from strelton.core.scopes import isolation
from strelton.observability.tracing import continue_trace, start_transaction, tracing_enabled

from .web import ASGIMiddleware, WSGIMiddleware, report_exception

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

_INSTRUMENTED: set[str] = set()
_INSTRUMENTED_APPS: weakref.WeakSet[Any] = weakref.WeakSet()


def _app_instrumented(app: Any) -> bool:
    try:
        return app in _INSTRUMENTED_APPS
    except TypeError:
        return False


def _mark_app_instrumented(app: Any) -> None:
    try:
        _INSTRUMENTED_APPS.add(app)
    except TypeError:
        pass


def _mark_instrumented(name: str) -> None:
    if name in _INSTRUMENTED:
        return
    _INSTRUMENTED.add(name)
    with contextlib.suppress(Exception):
        from .registry import mark_integration

        mark_integration(name, "INSTRUMENTED")


def _status_code(exc: BaseException, default: int = 500) -> int:
    for attribute in ("status_code", "code", "status"):
        value = getattr(exc, attribute, None)
        if isinstance(value, int):
            return value
        if isinstance(value, str) and value.isdigit():
            return int(value)
    return default


def install_django() -> None:
    if "django" in _INSTRUMENTED:
        return
    from django.core.exceptions import PermissionDenied
    from django.core.signals import got_request_exception
    from django.http import Http404

    def _receiver(sender=None, request=None, **kwargs):
        exc = sys.exc_info()[1]
        if exc is None or isinstance(exc, (Http404, PermissionDenied)):
            return
        report_exception(exc, framework="django")

    got_request_exception.connect(
        _receiver, weak=False, dispatch_uid="strelton.django.errors"
    )
    _mark_instrumented("django")


def install_flask(app: Any) -> None:
    if _app_instrumented(app) or not hasattr(app, "add_url_rule"):
        return
    from flask import got_request_exception
    from werkzeug.exceptions import HTTPException

    def _receiver(sender, exception=None, **kwargs):
        exc = exception or sys.exc_info()[1]
        if exc is None:
            return
        if isinstance(exc, HTTPException) and _status_code(exc) < 500:
            return
        report_exception(exc, framework="flask")

    got_request_exception.connect(_receiver, app, weak=False)
    _mark_app_instrumented(app)
    _mark_instrumented("flask")


def install_bottle(app: Any) -> None:
    if _app_instrumented(app):
        return
    if not hasattr(app, "plugins") or not hasattr(app, "install"):
        return
    import bottle

    class _StreltonBottlePlugin:
        name = "strelton"
        api = 2

        def apply(self, callback, route):
            @functools.wraps(callback)
            def wrapper(*args, **kwargs):
                try:
                    return callback(*args, **kwargs)
                except bottle.HTTPResponse:
                    raise
                except Exception as exc:
                    report_exception(exc, framework="bottle")
                    raise

            return wrapper

    if not any(getattr(plugin, "name", "") == "strelton" for plugin in app.plugins):
        app.install(_StreltonBottlePlugin())
    _mark_app_instrumented(app)
    _mark_instrumented("bottle")


def install_falcon(app: Any) -> None:
    if _app_instrumented(app):
        return
    if not hasattr(app, "add_error_handler"):
        return
    import falcon

    http_types = tuple(
        value
        for value in (
            getattr(falcon, "HTTPError", None),
            getattr(falcon, "HTTPStatus", None),
        )
        if isinstance(value, type)
    )

    def _handler(request, response, exc, params):
        if http_types and isinstance(exc, http_types):
            raise exc
        report_exception(exc, framework="falcon")
        raise falcon.HTTPInternalServerError()

    app.add_error_handler(Exception, _handler)
    _mark_app_instrumented(app)
    _mark_instrumented("falcon")


def install_quart(app: Any) -> None:
    if _app_instrumented(app):
        return
    if not hasattr(app, "add_url_rule"):
        return
    from quart import got_request_exception
    from werkzeug.exceptions import HTTPException

    def _receiver(sender, exception=None, **kwargs):
        exc = exception or sys.exc_info()[1]
        if exc is None:
            return
        if isinstance(exc, HTTPException) and _status_code(exc) < 500:
            return
        report_exception(exc, framework="quart")

    got_request_exception.connect(_receiver, app, weak=False)
    _mark_app_instrumented(app)
    _mark_instrumented("quart")


def install_litestar(app: Any) -> None:
    if _app_instrumented(app):
        return
    if not hasattr(app, "after_exception"):
        return
    from litestar.exceptions import HTTPException

    async def _hook(exc, scope, state=None):
        if isinstance(exc, HTTPException) and _status_code(exc) < 500:
            return
        report_exception(exc, framework="litestar")

    hooks = getattr(app, "after_exception", None)
    if isinstance(hooks, list):
        hooks.append(_hook)
    else:
        app.after_exception = [*getattr(app, "after_exception", ()), _hook]
    _mark_app_instrumented(app)
    _mark_instrumented("litestar")


def install_tornado() -> None:
    if "tornado" in _INSTRUMENTED:
        return
    import tornado.web

    original = tornado.web.RequestHandler.log_exception

    def log_exception(self, typ, value, tb):
        if value is not None:
            if not (
                isinstance(value, tornado.web.HTTPError)
                and _status_code(value) < 500
            ):
                report_exception(value, framework="tornado")
        return original(self, typ, value, tb)

    tornado.web.RequestHandler.log_exception = log_exception
    _mark_instrumented("tornado")


def install_sanic(app: Any) -> None:
    if _app_instrumented(app):
        return
    if not hasattr(app, "exception"):
        return
    from sanic.exceptions import SanicException

    @app.exception(Exception)
    async def _handler(request, exc):
        if not (isinstance(exc, SanicException) and _status_code(exc) < 500):
            report_exception(exc, framework="sanic")
        return app.error_handler.default(request, exc)

    _mark_app_instrumented(app)
    _mark_instrumented("sanic")


def install_blacksheep(app: Any) -> None:
    if _app_instrumented(app):
        return
    if not hasattr(app, "exception_handler"):
        return
    from blacksheep.server.responses import text

    @app.exception_handler(Exception)
    async def _handler(application, request, exc):
        status = _status_code(exc)
        if status < 500:
            return text("", status=status)
        report_exception(exc, framework="blacksheep")
        return text("Internal Server Error", status=500)

    _mark_app_instrumented(app)
    _mark_instrumented("blacksheep")


def install_robyn(app: Any) -> None:
    if _app_instrumented(app):
        return
    if not hasattr(app, "exception"):
        return
    import robyn

    def _handler(exc):
        report_exception(exc, framework="robyn")
        return robyn.Response(status_code=500, description="Internal Server Error")

    app.exception(_handler)
    _mark_app_instrumented(app)
    _mark_instrumented("robyn")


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
    if name == "django":
        return django_instrument(app, handler=handler, tracing=tracing)
    if name == "flask":
        return flask_instrument(app, handler=handler, tracing=tracing)
    if name == "fastapi":
        return fastapi_instrument(app, handler=handler, tracing=tracing)
    if name == "starlette":
        return starlette_instrument(app, handler=handler, tracing=tracing)
    if name == "sanic":
        return sanic_instrument(app, handler=handler, tracing=tracing)
    if name == "bottle":
        return bottle_instrument(
            app, handler=handler, tracing=tracing, slow_ms=slow_ms
        )
    if name == "falcon":
        return falcon_instrument(
            app, handler=handler, tracing=tracing, slow_ms=slow_ms
        )
    if name == "quart":
        return quart_instrument(
            app, handler=handler, tracing=tracing, slow_ms=slow_ms
        )
    if name == "litestar":
        return litestar_instrument(
            app, handler=handler, tracing=tracing, slow_ms=slow_ms
        )
    if name == "aiohttp":
        return aiohttp_middleware(handler=handler, tracing=tracing)
    if name == "tornado":
        install_tornado()
        return app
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
    raise ValueError(f"unsupported framework: {framework}")


def django_instrument(
    app: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
) -> Any:
    install_django()
    return WSGIMiddleware(app, handler=handler, framework="django", tracing=tracing)


def flask_instrument(
    app: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
) -> Any:
    install_flask(app)
    return WSGIMiddleware(app, handler=handler, framework="flask", tracing=tracing)


def fastapi_instrument(
    app: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
) -> Any:
    _mark_instrumented("fastapi")
    return ASGIMiddleware(app, handler=handler, framework="fastapi", tracing=tracing)


def starlette_instrument(
    app: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
) -> Any:
    _mark_instrumented("starlette")
    return ASGIMiddleware(app, handler=handler, framework="starlette", tracing=tracing)


def aiohttp_middleware(
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
) -> Callable[..., Awaitable[Any]]:
    on_event = handler
    _mark_instrumented("aiohttp")

    async def middleware(
        request: Any,
        handler: Callable[..., Awaitable[Any]],
    ) -> Any:
        from aiohttp import web

        started = time.perf_counter()
        request_id = uuid.uuid4().hex
        method = str(getattr(request, "method", ""))
        path = str(getattr(request, "path", ""))
        event = _event("aiohttp", request_id, method, path)
        span = _start_span(event, tracing, _headers(request))
        try:
            with isolation(request_id=request_id, http_method=method, http_path=path):
                response = await handler(request)
            event["status"] = int(getattr(response, "status", 0) or 0)
            return response
        except (web.HTTPException, asyncio.CancelledError):
            raise
        except Exception as exc:
            report_exception(exc, framework="aiohttp")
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
        event["status"] = int(getattr(response, "status", 0) or 0)
        _finish(event, span, started, handler)
        return response

    return request_middleware, response_middleware


def sanic_instrument(
    app: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
) -> Any:
    install_sanic(app)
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
    _mark_instrumented("tornado")

    @functools.wraps(function)
    async def wrapper(request_handler: Any, *args: Any, **kwargs: Any) -> Any:
        import tornado.web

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
        except asyncio.CancelledError:
            raise
        except tornado.web.HTTPError as exc:
            if _status_code(exc) >= 500:
                report_exception(exc, framework="tornado")
            raise
        except Exception as exc:
            report_exception(exc, framework="tornado")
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


def litestar_instrument(
    app: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    tracing: Optional[bool] = None,
    slow_ms: float = 500.0,
) -> Any:
    install_litestar(app)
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
    install_quart(app)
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
    install_blacksheep(app)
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
    install_robyn(app)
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
    install_falcon(app)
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
    install_bottle(app)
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
    "install_blacksheep",
    "install_bottle",
    "install_django",
    "install_falcon",
    "install_flask",
    "install_litestar",
    "install_quart",
    "install_robyn",
    "install_sanic",
    "install_tornado",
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
