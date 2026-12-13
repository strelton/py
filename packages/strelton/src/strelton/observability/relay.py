import asyncio
import importlib
import json
import threading
import time
import urllib.parse
from collections.abc import Mapping
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPSConnection
from typing import Any

from strelton.core.connection import Connection, parse_connection

_MAX_BODY = 256 * 1024
_STATUS_TEXT = {
    200: "OK",
    202: "Accepted",
    400: "Bad Request",
    403: "Forbidden",
    405: "Method Not Allowed",
    413: "Payload Too Large",
    429: "Too Many Requests",
    502: "Bad Gateway",
}


class RelayError(ValueError):
    pass


@dataclass(frozen=True)
class RelayConfig:
    dsn: str
    allowed_origins: tuple[str, ...] = ()
    max_bytes: int = _MAX_BODY
    rate_limit: int = 60
    rate_window: float = 60.0
    timeout: float = 2.0

    def __post_init__(self) -> None:
        if self.max_bytes < 1:
            raise RelayError("max_bytes must be at least 1")
        if self.rate_limit < 1:
            raise RelayError("rate_limit must be at least 1")
        if self.rate_window <= 0:
            raise RelayError("rate_window must be positive")
        parse_connection(self.dsn)


class RateLimiter:
    def __init__(self, limit: int, window: float) -> None:
        self._limit = limit
        self._window = window
        self._lock = threading.Lock()
        self._hits: dict[str, list[float]] = {}

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            hits = [stamp for stamp in self._hits.get(key, ()) if now - stamp < self._window]
            if len(hits) >= self._limit:
                self._hits[key] = hits
                return False
            hits.append(now)
            self._hits[key] = hits
            return True


class Relay:
    def __init__(self, config: RelayConfig) -> None:
        self.config = config
        self.connection: Connection = parse_connection(config.dsn)
        self.limiter = RateLimiter(config.rate_limit, config.rate_window)

    def handle(
        self,
        method: str,
        headers: Mapping[str, str],
        body: bytes,
        client: str = "",
    ) -> tuple[int, dict[str, Any]]:
        normalized = {str(key).lower(): str(value) for key, value in headers.items()}
        if method.upper() != "POST":
            return 405, {"error": "method_not_allowed"}
        if not self._origin_allowed(normalized.get("origin", "")):
            return 403, {"error": "origin_not_allowed"}
        if len(body) > self.config.max_bytes:
            return 413, {"error": "payload_too_large"}
        if not body:
            return 400, {"error": "empty_body"}
        if client and not self.limiter.allow(client):
            return 429, {"error": "rate_limited"}
        return self._forward(normalized, body)

    def _origin_allowed(self, origin: str) -> bool:
        allowed = self.config.allowed_origins
        if not allowed:
            return False
        if "*" in allowed:
            return True
        return origin in allowed

    def _forward(
        self,
        headers: Mapping[str, str],
        body: bytes,
    ) -> tuple[int, dict[str, Any]]:
        outgoing = {
            "Content-Type": headers.get("content-type", "application/json"),
            "X-Strelton-Key": self.connection.key,
            "X-Strelton-Relay": "1",
        }
        encoding = headers.get("content-encoding")
        if encoding:
            outgoing["Content-Encoding"] = encoding
        agent = headers.get("user-agent")
        if agent:
            outgoing["User-Agent"] = agent[:200]
        status, payload = self._post(outgoing, body)
        if 200 <= status < 300:
            return status, {"accepted": True}
        if status == 429:
            return 429, {"error": "upstream_rate_limited"}
        return 502, {"error": "upstream_failed", "status": status, "payload": payload}

    def _post(
        self,
        headers: Mapping[str, str],
        body: bytes,
    ) -> tuple[int, Any]:
        parsed = urllib.parse.urlsplit(self.connection.envelope_url)
        connection_class = HTTPSConnection if parsed.scheme == "https" else HTTPConnection
        connection = connection_class(
            parsed.hostname or "",
            parsed.port,
            timeout=self.config.timeout,
        )
        path = parsed.path or "/"
        if parsed.query:
            path += "?" + parsed.query
        try:
            connection.request("POST", path, body=body, headers=dict(headers))
            response = connection.getresponse()
            raw = response.read()
            try:
                payload = json.loads(raw.decode("utf-8")) if raw else {}
            except (UnicodeDecodeError, json.JSONDecodeError):
                payload = {}
            return int(response.status), payload
        except Exception:
            return 0, {}
        finally:
            connection.close()


class RelayASGI:
    def __init__(self, config: RelayConfig) -> None:
        self.relay = Relay(config)

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            return
        body = await _read_body(receive, self.relay.config.max_bytes)
        headers = {
            key.decode("latin-1").lower(): value.decode("latin-1")
            for key, value in scope.get("headers", [])
        }
        client = str(scope.get("client", ("", 0))[0])
        status, payload = await asyncio.to_thread(
            self.relay.handle,
            scope.get("method", ""),
            headers,
            body,
            client,
        )
        raw = json.dumps(payload, sort_keys=True).encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": status,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(raw)).encode("ascii")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": raw})


class RelayWSGI:
    def __init__(self, config: RelayConfig) -> None:
        self.relay = Relay(config)

    def __call__(self, environ: dict[str, Any], start_response: Any) -> list[bytes]:
        body = _read_wsgi_body(environ, self.relay.config.max_bytes)
        headers = {
            key[5:].replace("_", "-").lower(): value
            for key, value in environ.items()
            if key.startswith("HTTP_")
        }
        headers["content-type"] = environ.get("CONTENT_TYPE", "application/json")
        status, payload = self.relay.handle(
            environ.get("REQUEST_METHOD", ""),
            headers,
            body,
            environ.get("REMOTE_ADDR", ""),
        )
        raw = json.dumps(payload, sort_keys=True).encode("utf-8")
        start_response(
            f"{status} {_STATUS_TEXT.get(status, 'Error')}",
            [
                ("Content-Type", "application/json"),
                ("Content-Length", str(len(raw))),
            ],
        )
        return [raw]


def asgi_app(config: RelayConfig) -> RelayASGI:
    return RelayASGI(config)


def wsgi_app(config: RelayConfig) -> RelayWSGI:
    return RelayWSGI(config)


def django_view(config: RelayConfig) -> Any:
    relay = Relay(config)

    def view(request: Any) -> Any:
        json_response = importlib.import_module("django.http").JsonResponse
        status, payload = relay.handle(
            request.method,
            request.headers,
            request.body,
            request.META.get("REMOTE_ADDR", ""),
        )
        return json_response(payload, status=status)

    return view


def flask_blueprint(config: RelayConfig, url_prefix: str = "/strelton") -> Any:
    flask = importlib.import_module("flask")
    relay = Relay(config)
    blueprint = flask.Blueprint("strelton_relay", __name__, url_prefix=url_prefix)

    def relay_endpoint() -> Any:
        request = flask.request
        status, payload = relay.handle(
            request.method,
            request.headers,
            request.get_data(),
            request.remote_addr or "",
        )
        return flask.jsonify(payload), status

    blueprint.add_url_rule("/relay", view_func=relay_endpoint, methods=["POST"])
    return blueprint


def fastapi_router(config: RelayConfig, prefix: str = "/strelton") -> Any:
    fastapi = importlib.import_module("fastapi")
    responses = importlib.import_module("fastapi.responses")
    relay = Relay(config)
    router = fastapi.APIRouter(prefix=prefix)

    async def relay_endpoint(request: Any) -> Any:
        status, payload = await asyncio.to_thread(
            relay.handle,
            request.method,
            request.headers,
            await request.body(),
            request.client.host if request.client else "",
        )
        return responses.JSONResponse(payload, status_code=status)

    relay_endpoint.__annotations__["request"] = importlib.import_module(
        "starlette.requests"
    ).Request
    router.add_api_route("/relay", relay_endpoint, methods=["POST"])
    return router


def starlette_route(config: RelayConfig, path: str = "/strelton/relay") -> Any:
    responses = importlib.import_module("starlette.responses")
    routing = importlib.import_module("starlette.routing")
    relay = Relay(config)

    async def endpoint(request: Any) -> Any:
        status, payload = await asyncio.to_thread(
            relay.handle,
            request.method,
            request.headers,
            await request.body(),
            request.client.host if request.client else "",
        )
        return responses.JSONResponse(payload, status_code=status)

    return routing.Route(path, endpoint, methods=["POST"])


async def _read_body(receive: Any, limit: int) -> bytes:
    chunks: list[bytes] = []
    size = 0
    while True:
        message = await receive()
        if message.get("type") != "http.request":
            break
        chunk = message.get("body", b"")
        size += len(chunk)
        if size > limit:
            return b"x" * (limit + 1)
        chunks.append(chunk)
        if not message.get("more_body", False):
            break
    return b"".join(chunks)


def _read_wsgi_body(environ: Mapping[str, Any], limit: int) -> bytes:
    stream = environ.get("wsgi.input")
    if stream is None:
        return b""
    try:
        length = int(environ.get("CONTENT_LENGTH", "0") or 0)
    except ValueError:
        length = 0
    data = stream.read(min(length, limit + 1) if length else limit + 1)
    return bytes(data) if data else b""


__all__ = [
    "RateLimiter",
    "Relay",
    "RelayASGI",
    "RelayConfig",
    "RelayError",
    "RelayWSGI",
    "asgi_app",
    "django_view",
    "fastapi_router",
    "flask_blueprint",
    "starlette_route",
    "wsgi_app",
]
