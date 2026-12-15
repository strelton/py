from __future__ import annotations

import asyncio
import contextlib
import functools
import inspect
import time
import urllib.parse
import uuid
from collections.abc import Awaitable, Callable
from typing import Any, Optional

from strelton.core.scopes import isolation
from strelton.core.stack import capture_exception
from strelton.observability.tracing import continue_trace, start_transaction, tracing_enabled


def _status_code(status: Any) -> int:
    if isinstance(status, int) and not isinstance(status, bool):
        return status
    try:
        return int(str(status).split(" ", 1)[0])
    except (TypeError, ValueError, IndexError):
        return 0


def _emit(
    handler: Callable[[dict[str, Any]], None],
    event: dict[str, Any],
) -> None:
    try:
        handler(event)
    except Exception:
        return


def _noop(event: dict[str, Any]) -> None:
    return None


_DEFAULT_SLOW_MS = 500.0
_MAX_ID = 128
_CORRELATION_HEADERS = (
    "x-request-id",
    "x-correlation-id",
    "x-trace-id",
    "traceparent",
)
_CAPTURED_ATTRIBUTE = "__strelton_captured__"


def _text(value: Any, limit: int = _MAX_ID) -> str:
    if value is None:
        return ""
    text = (
        value.decode("latin-1", "replace")
        if isinstance(value, bytes)
        else str(value)
    )
    text = "".join(
        character
        for character in text.strip()
        if character.isalnum() or character in "-_.:/"
    )
    return text[:limit]


def _request_id(headers: dict[str, str]) -> str:
    for name in _CORRELATION_HEADERS:
        value = _text(headers.get(name, ""))
        if value:
            return value
    return uuid.uuid4().hex


def _route_from_scope(scope: dict[str, Any], fallback: str) -> str:
    route = scope.get("route")
    if isinstance(route, str):
        return route
    for attribute in ("path_format", "path"):
        value = getattr(route, attribute, None)
        if isinstance(value, str) and value:
            return value
    endpoint = scope.get("endpoint")
    name = getattr(endpoint, "__name__", None)
    return str(name) if isinstance(name, str) and name else fallback


def _route_from_environ(environ: dict[str, Any], fallback: str) -> str:
    value = environ.get("strelton.route")
    if isinstance(value, str) and value:
        return value
    return fallback


def _append_header(
    headers: list[tuple[Any, Any]],
    name: Any,
    value: Any,
) -> list[tuple[Any, Any]]:
    lowered = (
        name.decode("latin-1") if isinstance(name, bytes) else str(name)
    ).lower()
    for key, _ in headers:
        key_name = (
            key.decode("latin-1") if isinstance(key, bytes) else str(key)
        ).lower()
        if key_name == lowered:
            return headers
    return [*headers, (name, value)]


def _mark_captured(exc: BaseException) -> None:
    with contextlib.suppress(Exception):
        setattr(exc, _CAPTURED_ATTRIBUTE, True)


def _is_captured(exc: BaseException) -> bool:
    return bool(getattr(exc, _CAPTURED_ATTRIBUTE, False))


def _control_flow(exc: BaseException) -> bool:
    if isinstance(exc, (KeyboardInterrupt, GeneratorExit, asyncio.CancelledError)):
        return True
    return isinstance(exc, SystemExit) and exc.code in (None, 0)


def _capture(exc: BaseException, event: dict[str, Any], span: Any) -> None:
    if _control_flow(exc):
        return
    event["exception"] = capture_exception(exc)
    _mark_captured(exc)
    if span is not None:
        span.set_status("error", type(exc).__name__)


def _finish(
    event: dict[str, Any],
    span: Any,
    started: float,
    handler: Callable[[dict[str, Any]], None],
    slow_ms: float,
) -> None:
    event["duration_ms"] = round((time.perf_counter() - started) * 1000.0, 3)
    event["slow"] = event["duration_ms"] >= slow_ms
    if span is not None:
        span.set_attribute("http.duration_ms", event["duration_ms"])
        span.set_attribute("http.slow", event["slow"])
        if event.get("route"):
            span.set_attribute("http.route", event["route"])
        span.finish()
    _emit(handler, event)


def _background_event(exc: BaseException) -> dict[str, Any]:
    return {
        "type": "background",
        "event_type": "exception",
        "level": "error",
        "mechanism": "background_task",
        "exception": capture_exception(exc),
    }


def _emit_background(
    event: dict[str, Any],
    handler: Optional[Callable[[dict[str, Any]], None]],
) -> None:
    if handler is not None:
        _emit(handler, event)
        return
    try:
        import strelton

        strelton.capture_event(event)
    except Exception:
        return


def _wsgi_path(environ: dict[str, Any]) -> str:
    script = str(environ.get("SCRIPT_NAME", "") or "").rstrip("/")
    path_info = str(environ.get("PATH_INFO", "") or "/")
    if not path_info.startswith("/"):
        path_info = f"/{path_info}"
    return f"{script}{path_info}" or "/"


def _host_parts(value: Any) -> tuple[str, Optional[int]]:
    text = str(value or "").strip()
    if not text:
        return "", None
    candidate = text if "://" in text else f"//{text}"
    try:
        parsed = urllib.parse.urlsplit(candidate)
        hostname = parsed.hostname or ""
        port = parsed.port
    except ValueError:
        return text, None
    return hostname, port


def _wsgi_span_attributes(environ: dict[str, Any]) -> dict[str, Any]:
    method = str(environ.get("REQUEST_METHOD", "")).upper()
    path = _wsgi_path(environ)
    scheme = str(
        environ.get("HTTP_X_FORWARDED_PROTO")
        or environ.get("wsgi.url_scheme")
        or "http"
    ).split(",", 1)[0].strip().lower()
    host = str(environ.get("HTTP_HOST") or environ.get("SERVER_NAME") or "")
    attributes: dict[str, Any] = {
        "http.method": method,
        "http.path": path,
        "http.request.method": method,
        "url.path": path,
        "network.protocol.name": scheme,
    }
    hostname, host_port = _host_parts(host)
    if hostname:
        attributes["server.address"] = hostname
        attributes["url.full"] = f"{scheme}://{host}{path}"
        if host_port is not None:
            attributes["server.port"] = host_port
    port = environ.get("SERVER_PORT")
    if port:
        with contextlib.suppress(TypeError, ValueError):
            attributes.setdefault("server.port", int(port))
    client = environ.get("REMOTE_ADDR")
    if client:
        attributes["client.address"] = str(client)
    user_agent = environ.get("HTTP_USER_AGENT")
    if user_agent:
        attributes["user_agent.original"] = str(user_agent)
    return attributes


def _asgi_span_attributes(scope: dict[str, Any], path: str) -> dict[str, Any]:
    method = str(scope.get("method", "")).upper()
    scheme = str(scope.get("scheme", "") or "http")
    headers = _asgi_trace_headers(scope)
    host = headers.get("host", "")
    attributes: dict[str, Any] = {
        "http.method": method,
        "http.path": path,
        "http.request.method": method,
        "url.path": path,
        "network.protocol.name": scheme,
    }
    if host:
        hostname, host_port = _host_parts(host)
        attributes["server.address"] = hostname or host
        attributes["url.full"] = f"{scheme}://{host}{path}"
        if host_port is not None:
            attributes["server.port"] = host_port
    client = scope.get("client")
    if client:
        attributes["client.address"] = str(client[0])
    user_agent = headers.get("user-agent")
    if user_agent:
        attributes["user_agent.original"] = user_agent
    return attributes


def _wsgi_trace_headers(environ: dict[str, Any]) -> dict[str, str]:
    return {
        "sentry-trace": environ.get("HTTP_SENTRY_TRACE", ""),
        "traceparent": environ.get("HTTP_TRACEPARENT", ""),
        "tracestate": environ.get("HTTP_TRACESTATE", ""),
        "baggage": environ.get("HTTP_BAGGAGE", ""),
        "b3": environ.get("HTTP_B3", ""),
        "x-b3-traceid": environ.get("HTTP_X_B3_TRACEID", ""),
        "x-b3-spanid": environ.get("HTTP_X_B3_SPANID", ""),
        "x-b3-sampled": environ.get("HTTP_X_B3_SAMPLED", ""),
    }


def _asgi_trace_headers(scope: dict[str, Any]) -> dict[str, str]:
    headers: dict[str, str] = {}
    for key, value in scope.get("headers", []):
        name = (
            key.decode("latin-1").lower()
            if isinstance(key, bytes)
            else str(key).lower()
        )
        text = (
            value.decode("latin-1")
            if isinstance(value, bytes)
            else str(value)
        )
        headers.setdefault(name, text)
    return headers


class WSGIMiddleware:
    def __init__(
        self,
        app: Callable[..., Any],
        handler: Optional[Callable[[dict[str, Any]], None]] = None,
        framework: str = "wsgi",
        tracing: Optional[bool] = None,
        slow_ms: float = _DEFAULT_SLOW_MS,
    ) -> None:
        self._app = app
        self._handler = handler or _noop
        self._framework = framework
        self._tracing = tracing
        self._slow_ms = max(0.0, float(slow_ms))

    def __call__(self, environ: dict[str, Any], start_response: Callable[..., Any]) -> Any:
        started = time.perf_counter()
        request_id = _request_id(
            {
                "x-request-id": str(environ.get("HTTP_X_REQUEST_ID", "")),
                "x-correlation-id": str(environ.get("HTTP_X_CORRELATION_ID", "")),
                "traceparent": str(environ.get("HTTP_TRACEPARENT", "")),
            }
        )
        status_holder = {"status": 0}

        def capture_start_response(
            status: Any,
            headers: list[tuple[str, str]],
            exc_info: Any = None,
        ) -> Any:
            status_holder["status"] = _status_code(status)
            updated = _append_header(list(headers), "x-request-id", request_id)
            if exc_info is None:
                return start_response(status, updated)
            return start_response(status, updated, exc_info)

        path = _wsgi_path(environ)
        event: dict[str, Any] = {
            "type": "request",
            "framework": self._framework,
            "request_id": request_id,
            "correlation_id": request_id,
            "method": environ.get("REQUEST_METHOD", ""),
            "path": path,
            "route": _route_from_environ(environ, path),
            "status": 0,
            "duration_ms": 0.0,
            "slow": False,
            "threshold_ms": self._slow_ms,
        }
        use_tracing = tracing_enabled() if self._tracing is None else self._tracing
        span = None
        if use_tracing:
            span = start_transaction(
                f"{event['method']} {event['route']}",
                op="http.server",
                attributes=_wsgi_span_attributes(environ),
                trace_context=continue_trace(_wsgi_trace_headers(environ)),
            )
            span.__enter__()
        try:
            with isolation(
                request_id=request_id,
                http_method=event["method"],
                http_path=path,
            ):
                return self._app(environ, capture_start_response)
        except BaseException as exc:
            if not _is_captured(exc):
                _capture(exc, event, span)
            raise
        finally:
            event["status"] = status_holder["status"]
            event["route"] = _route_from_environ(environ, event["route"])
            if span is not None:
                span.set_attribute("http.status_code", event["status"])
                span.set_attribute("http.response.status_code", event["status"])
                if event["status"] >= 500:
                    span.set_status("error", f"HTTP {event['status']}")
                elif event["status"]:
                    span.set_status("ok")
            _finish(event, span, started, self._handler, self._slow_ms)


class ASGIMiddleware:
    def __init__(
        self,
        app: Callable[..., Awaitable[Any]],
        handler: Optional[Callable[[dict[str, Any]], None]] = None,
        framework: str = "asgi",
        tracing: Optional[bool] = None,
        slow_ms: float = _DEFAULT_SLOW_MS,
    ) -> None:
        self._app = app
        self._handler = handler or _noop
        self._framework = framework
        self._tracing = tracing
        self._slow_ms = max(0.0, float(slow_ms))

    async def __call__(
        self,
        scope: dict[str, Any],
        receive: Callable[[], Awaitable[Any]],
        send: Callable[[dict[str, Any]], Awaitable[Any]],
    ) -> Any:
        scope_type = scope.get("type")
        if scope_type == "http":
            return await self._http(scope, receive, send)
        if scope_type == "websocket":
            return await self._websocket(scope, receive, send)
        if scope_type == "lifespan":
            return await self._lifespan(scope, receive, send)
        return await self._app(scope, receive, send)

    async def _http(
        self,
        scope: dict[str, Any],
        receive: Callable[[], Awaitable[Any]],
        send: Callable[[dict[str, Any]], Awaitable[Any]],
    ) -> Any:
        started = time.perf_counter()
        headers = _asgi_trace_headers(scope)
        request_id = _request_id(headers)
        status_holder = {"status": 0}

        async def capture_send(message: dict[str, Any]) -> Any:
            if message.get("type") == "http.response.start":
                status_holder["status"] = _status_code(message.get("status", 0))
                message["headers"] = _append_header(
                    list(message.get("headers") or []),
                    b"x-request-id",
                    request_id.encode("latin-1", "replace"),
                )
            return await send(message)

        path = str(scope.get("path", ""))
        event: dict[str, Any] = {
            "type": "request",
            "framework": self._framework,
            "request_id": request_id,
            "correlation_id": request_id,
            "method": scope.get("method", ""),
            "path": path,
            "route": _route_from_scope(scope, path),
            "status": 0,
            "duration_ms": 0.0,
            "slow": False,
            "threshold_ms": self._slow_ms,
        }
        use_tracing = tracing_enabled() if self._tracing is None else self._tracing
        span = None
        if use_tracing:
            attributes = _asgi_span_attributes(scope, path)
            attributes["http.route"] = event["route"]
            span = start_transaction(
                f"{event['method']} {event['route']}",
                op="http.server",
                attributes=attributes,
                trace_context=continue_trace(headers),
            )
            span.__enter__()
        try:
            with isolation(
                request_id=request_id,
                http_method=event["method"],
                http_path=path,
            ):
                return await self._app(scope, receive, capture_send)
        except BaseException as exc:
            if not _is_captured(exc):
                _capture(exc, event, span)
            raise
        finally:
            event["status"] = status_holder["status"]
            event["route"] = _route_from_scope(scope, event["route"])
            if span is not None:
                span.set_attribute("http.status_code", event["status"])
                span.set_attribute("http.response.status_code", event["status"])
                if event["status"] >= 500:
                    span.set_status("error", f"HTTP {event['status']}")
                elif event["status"]:
                    span.set_status("ok")
            _finish(event, span, started, self._handler, self._slow_ms)

    async def _websocket(
        self,
        scope: dict[str, Any],
        receive: Callable[[], Awaitable[Any]],
        send: Callable[[dict[str, Any]], Awaitable[Any]],
    ) -> Any:
        started = time.perf_counter()
        headers = _asgi_trace_headers(scope)
        request_id = _request_id(headers)
        status_holder = {"status": 0}

        async def capture_send(message: dict[str, Any]) -> Any:
            if message.get("type") == "websocket.close":
                status_holder["status"] = _status_code(
                    message.get("code", 1000) or 1000
                )
            return await send(message)

        path = str(scope.get("path", ""))
        event: dict[str, Any] = {
            "type": "websocket",
            "framework": self._framework,
            "request_id": request_id,
            "correlation_id": request_id,
            "method": "WEBSOCKET",
            "path": path,
            "route": _route_from_scope(scope, path),
            "status": 0,
            "duration_ms": 0.0,
            "slow": False,
            "threshold_ms": self._slow_ms,
        }
        use_tracing = tracing_enabled() if self._tracing is None else self._tracing
        span = None
        if use_tracing:
            span = start_transaction(
                f"WEBSOCKET {event['route']}",
                op="websocket.server",
                attributes=_asgi_span_attributes(scope, path),
                trace_context=continue_trace(headers),
            )
            span.__enter__()
        try:
            with isolation(
                request_id=request_id,
                http_method="WEBSOCKET",
                http_path=path,
            ):
                return await self._app(scope, receive, capture_send)
        except BaseException as exc:
            if not _is_captured(exc):
                _capture(exc, event, span)
            raise
        finally:
            event["status"] = status_holder["status"]
            event["route"] = _route_from_scope(scope, event["route"])
            _finish(event, span, started, self._handler, self._slow_ms)

    async def _lifespan(
        self,
        scope: dict[str, Any],
        receive: Callable[[], Awaitable[Any]],
        send: Callable[[dict[str, Any]], Awaitable[Any]],
    ) -> Any:
        started = time.perf_counter()
        phase = {"name": "startup"}
        status_holder = {"status": 0}

        async def capture_receive() -> Any:
            message = await receive()
            if message.get("type") == "lifespan.shutdown":
                phase["name"] = "shutdown"
            return message

        async def capture_send(message: dict[str, Any]) -> Any:
            if message.get("type") in {
                "lifespan.startup.complete",
                "lifespan.shutdown.complete",
            }:
                status_holder["status"] = 200
            elif message.get("type") in {
                "lifespan.startup.failed",
                "lifespan.shutdown.failed",
            }:
                status_holder["status"] = 500
            return await send(message)

        event: dict[str, Any] = {
            "type": "lifespan",
            "framework": self._framework,
            "phase": phase["name"],
            "status": 0,
            "duration_ms": 0.0,
        }
        try:
            return await self._app(scope, capture_receive, capture_send)
        except BaseException as exc:
            _capture(exc, event, None)
            raise
        finally:
            event["phase"] = phase["name"]
            event["status"] = status_holder["status"]
            event["duration_ms"] = round((time.perf_counter() - started) * 1000.0, 3)
            _emit(self._handler, event)


def wsgi_middleware(
    app: Callable[..., Any],
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    framework: str = "wsgi",
    tracing: Optional[bool] = None,
    slow_ms: float = _DEFAULT_SLOW_MS,
) -> WSGIMiddleware:
    return WSGIMiddleware(
        app,
        handler=handler,
        framework=framework,
        tracing=tracing,
        slow_ms=slow_ms,
    )


def asgi_middleware(
    app: Callable[..., Awaitable[Any]],
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    framework: str = "asgi",
    tracing: Optional[bool] = None,
    slow_ms: float = _DEFAULT_SLOW_MS,
) -> ASGIMiddleware:
    return ASGIMiddleware(
        app,
        handler=handler,
        framework=framework,
        tracing=tracing,
        slow_ms=slow_ms,
    )


def capture_background(
    function: Optional[Callable[..., Any]] = None,
    *,
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
) -> Any:
    def decorate(target: Callable[..., Any]) -> Callable[..., Any]:
        if inspect.iscoroutinefunction(target):

            @functools.wraps(target)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                try:
                    return await target(*args, **kwargs)
                except BaseException as exc:
                    if not _is_captured(exc) and not _control_flow(exc):
                        event = _background_event(exc)
                        _mark_captured(exc)
                        _emit_background(event, handler)
                    raise

            return async_wrapper

        @functools.wraps(target)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            try:
                return target(*args, **kwargs)
            except BaseException as exc:
                if not _is_captured(exc) and not _control_flow(exc):
                    event = _background_event(exc)
                    _mark_captured(exc)
                    _emit_background(event, handler)
                raise

        return wrapper

    if function is None:
        return decorate
    return decorate(function)


__all__ = [
    "ASGIMiddleware",
    "WSGIMiddleware",
    "asgi_middleware",
    "capture_background",
    "wsgi_middleware",
]
