import asyncio
import contextlib
import json
from typing import Any
from wsgiref.util import setup_testing_defaults

from strelton.frameworks import (
    ASGI_FRAMEWORKS,
    CORE_FRAMEWORKS,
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
        == set(CORE_FRAMEWORKS)
        | set(ASGI_FRAMEWORKS)
        | set(WSGI_FRAMEWORKS)
        | {"aiohttp", "sanic", "tornado"}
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
        == set(WSGI_FRAMEWORKS) | set(ASGI_FRAMEWORKS) | {"aiohttp", "tornado"}
        and all(event["duration_ms"] >= 0 for event in events)
    )

    real_events: list[dict[str, Any]] = []
    checks["real_falcon"] = _real_falcon(real_events)
    checks["real_bottle"] = _real_bottle(real_events)
    checks["real_pyramid"] = _real_pyramid(real_events)
    checks["real_aiohttp"] = _real_aiohttp(real_events)
    checks["real_tornado"] = _real_tornado(real_events)
    checks["real_quart"] = _real_quart(real_events)
    checks["real_litestar"] = _real_litestar(real_events)
    checks["real_sanic"] = _real_sanic(real_events)
    checks["real_events"] = (
        not real_events
        or {event["framework"] for event in real_events} <= set(SUPPORTED_FRAMEWORKS)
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


def _call_wsgi(app, path: str) -> tuple[str, bytes]:
    environ: dict[str, Any] = {}
    setup_testing_defaults(environ)
    environ["REQUEST_METHOD"] = "GET"
    environ["PATH_INFO"] = path
    captured: dict[str, str] = {}

    def start_response(status, headers, exc_info=None):
        captured["status"] = status
        return None

    body = b"".join(app(environ, start_response))
    return captured.get("status", ""), body


def _real_falcon(events: list[dict[str, Any]]) -> bool:
    try:
        import falcon
    except ImportError:
        return True

    class Resource:
        def on_get(self, request, response):
            response.media = {"ok": True}

    app = falcon.App()
    app.add_route("/falcon", Resource())
    wrapped = instrument_framework(app, "falcon", handler=events.append, tracing=False)
    status, body = _call_wsgi(wrapped, "/falcon")
    return status.startswith("200") and b'"ok"' in body


def _real_bottle(events: list[dict[str, Any]]) -> bool:
    try:
        import bottle
    except ImportError:
        return True
    app = bottle.Bottle()

    @app.route("/bottle")
    def index():
        return "ok"

    wrapped = instrument_framework(app, "bottle", handler=events.append, tracing=False)
    status, body = _call_wsgi(wrapped, "/bottle")
    return status.startswith("200") and body == b"ok"


def _real_pyramid(events: list[dict[str, Any]]) -> bool:
    try:
        from pyramid.config import Configurator
        from pyramid.response import Response
    except ImportError:
        return True
    config = Configurator()
    config.add_route("p050", "/pyramid")
    config.add_view(lambda request: Response("ok"), route_name="p050")
    wrapped = instrument_framework(
        config.make_wsgi_app(),
        "pyramid",
        handler=events.append,
        tracing=False,
    )
    status, body = _call_wsgi(wrapped, "/pyramid")
    return status.startswith("200") and body == b"ok"


def _real_aiohttp(events: list[dict[str, Any]]) -> bool:
    try:
        from aiohttp import web
        from aiohttp.test_utils import TestClient, TestServer
    except ImportError:
        return True

    async def run() -> tuple[int, str]:
        app = web.Application(
            middlewares=[
                web.middleware(
                    aiohttp_middleware(handler=events.append, tracing=False)
                )
            ]
        )

        async def handler(_request):
            return web.Response(text="ok")

        app.router.add_get("/aiohttp", handler)
        async with TestClient(TestServer(app)) as client:
            response = await client.get("/aiohttp")
            return response.status, await response.text()

    status, body = asyncio.run(run())
    return status == 200 and body == "ok"


def _real_tornado(events: list[dict[str, Any]]) -> bool:
    try:
        import tornado.testing
        import tornado.web
    except ImportError:
        return True

    class Handler(tornado.web.RequestHandler):
        async def get(self) -> None:
            self.write("ok")

    Handler.get = tornado_middleware(
        Handler.get,
        handler=events.append,
        tracing=False,
    )

    class Case(tornado.testing.AsyncHTTPTestCase):
        def get_app(self):
            return tornado.web.Application([(r"/tornado", Handler)])

    case = Case()
    case.setUp()
    try:
        response = case.fetch("/tornado")
        return response.code == 200 and response.body == b"ok"
    finally:
        case.tearDown()


def _real_quart(events: list[dict[str, Any]]) -> bool:
    try:
        from quart import Quart
    except ImportError:
        return True
    app = Quart("p050")

    @app.get("/quart")
    async def index() -> str:
        return "ok"

    return _asgi_request("quart", app, events, "/quart")


def _real_litestar(events: list[dict[str, Any]]) -> bool:
    try:
        from litestar import Litestar, get
    except ImportError:
        return True

    @get("/litestar")
    async def index() -> str:
        return "ok"

    return _asgi_request(
        "litestar",
        Litestar(route_handlers=[index]),
        events,
        "/litestar",
    )


def _real_sanic(events: list[dict[str, Any]]) -> bool:
    try:
        from sanic import Sanic, response
        from sanic_testing.testing import SanicTestClient
    except ImportError:
        return True
    app = Sanic("p050")

    @app.get("/sanic")
    async def index(_request):
        return response.text("ok")

    instrument_framework(app, "sanic", handler=events.append, tracing=False)
    _request, result = SanicTestClient(app).get("/sanic")
    return result.status == 200 and result.text == "ok"


def _asgi_request(
    name: str,
    app: Any,
    events: list[dict[str, Any]],
    path: str,
) -> bool:
    import httpx

    wrapped = instrument_framework(app, name, handler=events.append, tracing=False)

    async def run() -> tuple[int, str]:
        transport = httpx.ASGITransport(app=wrapped)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            response = await client.get(path)
            return response.status_code, response.text

    status, body = asyncio.run(run())
    return status == 200 and body == "ok"


if __name__ == "__main__":
    raise SystemExit(main())
