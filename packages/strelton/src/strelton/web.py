import time
import uuid
from collections.abc import Awaitable, Callable
from typing import Any, Optional

from .scopes import isolation
from .stack import capture_exception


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


class WSGIMiddleware:
    def __init__(
        self,
        app: Callable[..., Any],
        handler: Optional[Callable[[dict[str, Any]], None]] = None,
        framework: str = "wsgi",
    ) -> None:
        self._app = app
        self._handler = handler or _noop
        self._framework = framework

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
        try:
            with isolation(
                request_id=request_id,
                http_method=event["method"],
                http_path=event["path"],
            ):
                return self._app(environ, capture_start_response)
        except BaseException as exc:
            event["exception"] = capture_exception(exc)
            raise
        finally:
            event["status"] = status_holder["status"]
            event["duration_ms"] = round((time.perf_counter() - started) * 1000.0, 3)
            _emit(self._handler, event)


class ASGIMiddleware:
    def __init__(
        self,
        app: Callable[..., Awaitable[Any]],
        handler: Optional[Callable[[dict[str, Any]], None]] = None,
        framework: str = "asgi",
    ) -> None:
        self._app = app
        self._handler = handler or _noop
        self._framework = framework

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
        try:
            with isolation(
                request_id=request_id,
                http_method=event["method"],
                http_path=event["path"],
            ):
                return await self._app(scope, receive, capture_send)
        except BaseException as exc:
            event["exception"] = capture_exception(exc)
            raise
        finally:
            event["status"] = status_holder["status"]
            event["duration_ms"] = round((time.perf_counter() - started) * 1000.0, 3)
            _emit(self._handler, event)


def wsgi_middleware(
    app: Callable[..., Any],
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    framework: str = "wsgi",
) -> WSGIMiddleware:
    return WSGIMiddleware(app, handler=handler, framework=framework)


def asgi_middleware(
    app: Callable[..., Awaitable[Any]],
    handler: Optional[Callable[[dict[str, Any]], None]] = None,
    framework: str = "asgi",
) -> ASGIMiddleware:
    return ASGIMiddleware(app, handler=handler, framework=framework)


__all__ = ["ASGIMiddleware", "WSGIMiddleware", "asgi_middleware", "wsgi_middleware"]
