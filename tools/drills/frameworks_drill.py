import asyncio
import contextlib
import json
from typing import Any

from strelton.frameworks import (
    ASGI_FRAMEWORKS,
    SUPPORTED_FRAMEWORKS,
    WSGI_FRAMEWORKS,
    aiohttp_middleware,
    detect_framework,
    instrument_framework,
    tornado_middleware,
)


class Request:
    def __init__(self, method: str = "GET", path: str = "/x") -> None:
        self.method = method
        self.path = path
        self.headers = {"traceparent": "00-" + "a" * 32 + "-" + "b" * 16 + "-01"}


class Response:
    status = 200


def main() -> int:
    checks: dict[str, bool] = {}
    checks["detect"] = (
        detect_framework(["quart"]) == "quart"
        and detect_framework([]) is None
        and set(SUPPORTED_FRAMEWORKS)
        == set(ASGI_FRAMEWORKS) | set(WSGI_FRAMEWORKS) | {"aiohttp", "tornado"}
    )

    events: list[dict[str, Any]] = []

    def wsgi_app(environ, start_response):
        start_response("200 OK", [])
        return [b"ok"]

    for name in WSGI_FRAMEWORKS:
        middleware = instrument_framework(
            wsgi_app,
            name,
            handler=events.append,
            tracing=False,
        )
        body = middleware(
            {"REQUEST_METHOD": "GET", "PATH_INFO": f"/{name}"},
            lambda status, headers, exc_info=None: None,
        )
        checks[f"wsgi_{name}"] = body == [b"ok"]

    async def asgi_app(scope, receive, send):
        await send({"type": "http.response.start", "status": 204})
        await send({"type": "http.response.body", "body": b""})

    async def send(message):
        return None

    async def receive():
        return {"type": "http.request"}

    for name in ASGI_FRAMEWORKS:
        middleware = instrument_framework(
            asgi_app,
            name,
            handler=events.append,
            tracing=False,
        )
        asyncio.run(
            middleware(
                {
                    "type": "http",
                    "method": "GET",
                    "path": f"/{name}",
                    "headers": [],
                },
                receive,
                send,
            )
        )

    aiohttp_middleware_instance = aiohttp_middleware(
        handler=events.append,
        tracing=False,
    )

    async def next_handler(request):
        return Response()

    response = asyncio.run(aiohttp_middleware_instance(Request(), next_handler))
    checks["aiohttp"] = response.status == 200

    class Handler:
        request = Request("POST", "/tornado")

    async def get(handler):
        return "ok"

    wrapped = tornado_middleware(get, handler=events.append, tracing=False)
    checks["tornado"] = asyncio.run(wrapped(Handler())) == "ok"
    checks["tornado_factory"] = callable(
        instrument_framework(get, "tornado", handler=events.append, tracing=False)
    )

    checks["events"] = (
        len(events) == len(WSGI_FRAMEWORKS) + len(ASGI_FRAMEWORKS) + 2
        and {event["framework"] for event in events}
        == set(SUPPORTED_FRAMEWORKS)
        and all(event["duration_ms"] >= 0 for event in events)
    )

    def failing_app(environ, start_response):
        start_response("500 Internal Server Error", [])
        raise RuntimeError("boom")

    failed: list[dict[str, Any]] = []
    middleware = instrument_framework(
        failing_app,
        "pyramid",
        handler=failed.append,
        tracing=False,
    )
    with contextlib.suppress(RuntimeError):
        middleware(
            {"REQUEST_METHOD": "GET", "PATH_INFO": "/fail"},
            lambda status, headers, exc_info=None: None,
        )
    checks["error"] = (
        len(failed) == 1
        and failed[0]["status"] == 500
        and failed[0]["exception"]["type"] == "RuntimeError"
    )

    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
