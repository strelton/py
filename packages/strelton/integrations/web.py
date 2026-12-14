from __future__ import annotations

import contextlib
import time
import uuid
from collections.abc import Awaitable, Callable
from typing import Any, Optional

from strelton.core.scopes import isolation
from strelton.core.stack import capture_exception
from strelton.observability.tracing import continue_trace, start_transaction, tracing_enabled


def _status_code(status: str) -> int:
    try:
        return int(status.split(" ", 1)[0])
    except (ValueError, IndexError):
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


def _wsgi_span_attributes(environ: dict[str, Any]) -> dict[str, Any]:
    method = str(environ.get("REQUEST_METHOD", "")).upper()
    path = str(environ.get("PATH_INFO", "") or "/")
    scheme = str(environ.get("wsgi.url_scheme", "") or "http")
    host = str(environ.get("HTTP_HOST") or environ.get("SERVER_NAME") or "")
    attributes: dict[str, Any] = {
        "http.method": method,
        "http.path": path,
        "http.request.method": method,
        "url.path": path,
        "network.protocol.name": scheme,
    }
    if host:
        attributes["server.address"] = host
        attributes["url.full"] = f"{scheme}://{host}{path}"
    port = environ.get("SERVER_PORT")
    if port:
        with contextlib.suppress(TypeError, ValueError):
            attributes["server.port"] = int(port)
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
        attributes["server.address"] = host
        attributes["url.full"] = f"{scheme}://{host}{path}"
        if ":" in host:
            _, _, port = host.rpartition(":")
            if port.isdigit():
                attributes["server.port"] = int(port)
    client = scope.get("client")
    if client:
        attributes["client.address"] = str(client[0])
    user_agent = headers.get("user-agent")
    if user_agent:
        attributes["user_agent.original"] = user_agent
    return attributes


def _wsgi_trace_headers(environ: dict[str, Any]) -> dict[str, str]:
    return {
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
        headers[name] = text
    return headers


class WSGIMiddleware:
    def __init__(
        self,
        app: Callable[..., Any],
        handler: Optional[Callable[[dict[str, Any]], None]] = None,
        framework: str = "wsgi",
        tracing: Optional[bool] = None,
    ) -> None:
        self._app = app
        self._handler = handler or _noop
        self._framework = framework
        self._tracing = tracing

    def __call__(self, environ: dict[str, Any], start_response: Callable[..., Any]) -> Any:
        started = time.perf_counter()
        request_id = uuid.uuid4().hex
        status_holder = {"status": 0}

        def capture_start_response(
            status: str,
            headers: list[tuple[str, str]],
            exc_info: Any = None,
        ) -> Any:
            status_holder["status"] = _status_code(status)
            if exc_info is None:
                return start_response(status, headers)
            return start_response(status, headers, exc_info)

        event: dict[str, Any] = {
            "type": "request",
            "framework": self._framework,
            "request_id": request_id,
            "method": environ.get("REQUEST_METHOD", ""),
            "path": environ.get("PATH_INFO", ""),
            "status": 0,
            "duration_ms": 0.0,
        }
        use_tracing = tracing_enabled() if self._tracing is None else self._tracing
        span = None
        if use_tracing:
            span = start_transaction(
                f"{event['method']} {event['path']}",
                op="http.server",
                attributes=_wsgi_span_attributes(environ),
                trace_context=continue_trace(_wsgi_trace_headers(environ)),
            )
            span.__enter__()
        try:
            with isolation(
                request_id=request_id,
                http_method=event["method"],
                http_path=event["path"],
            ):
                return self._app(environ, capture_start_response)
        except BaseException as exc:
            event["exception"] = capture_exception(exc)
            if span is not None:
                span.set_status("error", type(exc).__name__)
            raise
        finally:
            event["status"] = status_holder["status"]
            event["duration_ms"] = round((time.perf_counter() - started) * 1000.0, 3)
            if span is not None:
                span.set_attribute("http.status_code", event["status"])
                if event["status"] >= 500:
                    span.set_status("error", f"HTTP {event['status']}")
                elif event["status"]:
                    span.set_status("ok")
                span.finish()
            _emit(self._handler, event)


class ASGIMiddleware:
    def __init__(
        self,
        app: Callable[..., Awaitable[Any]],
        handler: Optional[Callable[[dict[str, Any]], None]] = None,
        framework: str = "asgi",
        tracing: Optional[bool] = None,
    ) -> None:
        self._app = app
        self._handler = handler or _noop
        self._framework = framework
        self._tracing = tracing

    async def __call__(
        self,
        scope: dict[str, Any],
        receive: Callable[[], Awaitable[Any]],
        send: Callable[[dict[str, Any]], Awaitable[Any]],
    ) -> Any:
        if scope.get("type") != "http":
            return await self._app(scope, receive, send)
        started = time.perf_counter()
        request_id = uuid.uuid4().hex
        status_holder = {"status": 0}

        async def capture_send(message: dict[str, Any]) -> Any:
            if message.get("type") == "http.response.start":
                status_holder["status"] = int(message.get("status", 0))
            return await send(message)

        event: dict[str, Any] = {
            "type": "request",
            "framework": self._framework,
            "request_id": request_id,
            "method": scope.get("method", ""),
            "path": scope.get("path", ""),
            "status": 0,
            "duration_ms": 0.0,
        }
        use_tracing = tracing_enabled() if self._tracing is None else self._tracing
        span = None
        if use_tracing:
            route = scope.get("route")
            span_path = route if isinstance(route, str) else event["path"]
            attributes = _asgi_span_attributes(scope, event["path"])
            attributes["http.route"] = span_path
            span = start_transaction(
                f"{event['method']} {span_path}",
                op="http.server",
                attributes=attributes,
                trace_context=continue_trace(_asgi_trace_headers(scope)),
            )
            span.__enter__()
        try:
            with isolation(
                request_id=request_id,
                http_method=event["method"],
                http_path=event["path"],
            ):
                return await self._app(scope, receive, capture_send)
        except BaseException as exc:
            event["exception"] = capture_exception(exc)
            if span is not None:
                span.set_status("error", type(exc).__name__)
            raise
        finally:
            event["status"] = status_holder["status"]
            event["duration_ms"] = round((time.perf_counter() - started) * 1000.0, 3)
            if span is not None:
                span.set_attribute("http.status_code", event["status"])
                if event["status"] >= 500:
                    span.set_status("error", f"HTTP {event['status']}")
                elif event["status"]:
                    span.set_status("ok")
                span.finish()
            _emit(self._handler, event)


def wsgi_middleware(
    app: Callable[..., Any],
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    framework: str = "wsgi",
    tracing: Optional[bool] = None,
) -> WSGIMiddleware:
    return WSGIMiddleware(
        app,
        handler=handler,
        framework=framework,
        tracing=tracing,
    )


def asgi_middleware(
    app: Callable[..., Awaitable[Any]],
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    framework: str = "asgi",
    tracing: Optional[bool] = None,
) -> ASGIMiddleware:
    return ASGIMiddleware(
        app,
        handler=handler,
        framework=framework,
        tracing=tracing,
    )


__all__ = ["ASGIMiddleware", "WSGIMiddleware", "asgi_middleware", "wsgi_middleware"]
