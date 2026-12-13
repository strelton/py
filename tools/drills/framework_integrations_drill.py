import asyncio
import contextlib
import json
import sys
import types
from typing import Any
from wsgiref.util import setup_testing_defaults

from strelton.frameworks import (
    CORE_ASGI_FRAMEWORKS,
    CORE_FRAMEWORKS,
    CORE_WSGI_FRAMEWORKS,
    django_instrument,
    fastapi_instrument,
    flask_instrument,
    instrument_framework,
    starlette_instrument,
)


def main() -> int:
    checks: dict[str, bool] = {}
    checks["registry"] = set(CORE_FRAMEWORKS) == {
        "django",
        "flask",
        "fastapi",
        "starlette",
    }
    events: list[dict[str, Any]] = []

    def wsgi_app(environ, start_response):
        start_response("200 OK", [])
        return [b"ok"]

    for name in CORE_WSGI_FRAMEWORKS:
        wrapped = instrument_framework(wsgi_app, name, handler=events.append, tracing=False)
        status, body = _call_wsgi(wrapped, f"/{name}")
        checks[f"wsgi_{name}"] = status.startswith("200") and body == b"ok"

    async def asgi_app(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    for name in CORE_ASGI_FRAMEWORKS:
        wrapped = instrument_framework(asgi_app, name, handler=events.append, tracing=False)
        status, body = asyncio.run(_call_asgi(wrapped, f"/{name}"))
        checks[f"asgi_{name}"] = status == 200 and body == b"ok"

    checks["events"] = (
        len(events) == len(CORE_FRAMEWORKS)
        and {event["framework"] for event in events} == set(CORE_FRAMEWORKS)
        and all(event["status"] == 200 for event in events)
    )

    real_events: list[dict[str, Any]] = []
    checks["real_django"] = _real_django(real_events)
    checks["real_flask"] = _real_flask(real_events)
    checks["real_fastapi"] = _real_fastapi(real_events)
    checks["real_starlette"] = _real_starlette(real_events)
    checks["real_events"] = (
        {event["framework"] for event in real_events} == set(CORE_FRAMEWORKS)
        and all(event["duration_ms"] >= 0 for event in real_events)
    )
    checks["helpers"] = all(
        callable(function)
        for function in (
            django_instrument,
            flask_instrument,
            fastapi_instrument,
            starlette_instrument,
        )
    )

    def failing_app(environ, start_response):
        start_response("500 Internal Server Error", [])
        raise RuntimeError("framework boom")

    failed: list[dict[str, Any]] = []
    wrapped = instrument_framework(failing_app, "flask", handler=failed.append, tracing=False)
    with contextlib.suppress(RuntimeError):
        _call_wsgi(wrapped, "/fail")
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


async def _call_asgi(app, path: str) -> tuple[int, bytes]:
    status = {"code": 0}
    chunks: list[bytes] = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        if message["type"] == "http.response.start":
            status["code"] = int(message.get("status", 0))
        elif message["type"] == "http.response.body":
            chunks.append(message.get("body", b""))

    await app(
        {
            "type": "http",
            "method": "GET",
            "path": path,
            "raw_path": path.encode(),
            "query_string": b"",
            "headers": [(b"traceparent", b"00-" + b"a" * 32 + b"-" + b"b" * 16 + b"-01")],
            "scheme": "http",
            "server": ("testserver", 80),
            "client": ("127.0.0.1", 12345),
            "root_path": "",
            "http_version": "1.1",
        },
        receive,
        send,
    )
    return status["code"], b"".join(chunks)


def _real_django(events: list[dict[str, Any]]) -> bool:
    try:
        from django.conf import settings
        from django.http import HttpResponse
        from django.urls import path
    except ImportError:
        return True
    if not settings.configured:
        module = types.ModuleType("strelton_drill_urls")
        module.urlpatterns = [
            path("django", lambda request: HttpResponse("ok")),
            path("django-fail", lambda request: 1 / 0),
        ]
        sys.modules["strelton_drill_urls"] = module
        settings.configure(
            DEBUG=False,
            SECRET_KEY="drill",
            ALLOWED_HOSTS=["*"],
            ROOT_URLCONF="strelton_drill_urls",
            MIDDLEWARE=[],
        )
    import django

    django.setup()
    from django.core.handlers.wsgi import WSGIHandler

    wrapped = django_instrument(WSGIHandler(), handler=events.append, tracing=False)
    status, body = _call_wsgi(wrapped, "/django")
    if not (status.startswith("200") and body == b"ok"):
        return False
    failure, _ = _call_wsgi(wrapped, "/django-fail")
    return failure.startswith("500")


def _real_flask(events: list[dict[str, Any]]) -> bool:
    try:
        from flask import Flask
    except ImportError:
        return True
    app = Flask(__name__)
    app.testing = False
    app.config["PROPAGATE_EXCEPTIONS"] = False

    @app.route("/flask")
    def index():
        return "ok"

    @app.route("/flask-fail")
    def fail():
        raise RuntimeError("flask boom")

    app.wsgi_app = flask_instrument(app.wsgi_app, handler=events.append, tracing=False)
    client = app.test_client()
    first = client.get("/flask")
    second = client.get("/flask-fail")
    return first.status_code == 200 and first.data == b"ok" and second.status_code == 500


def _real_fastapi(events: list[dict[str, Any]]) -> bool:
    try:
        from fastapi import FastAPI
    except ImportError:
        return True
    app = FastAPI()

    @app.get("/fastapi")
    def index():
        return {"ok": True}

    @app.get("/fastapi-fail")
    def fail():
        raise RuntimeError("fastapi boom")

    wrapped = fastapi_instrument(app, handler=events.append, tracing=False)
    status, body = asyncio.run(_call_asgi(wrapped, "/fastapi"))
    failure = False
    try:
        asyncio.run(_call_asgi(wrapped, "/fastapi-fail"))
    except RuntimeError:
        failure = True
    return status == 200 and b'"ok"' in body and failure


def _real_starlette(events: list[dict[str, Any]]) -> bool:
    try:
        from starlette.applications import Starlette
        from starlette.responses import PlainTextResponse
        from starlette.routing import Route
    except ImportError:
        return True

    async def index(request):
        return PlainTextResponse("ok")

    async def fail(request):
        raise RuntimeError("starlette boom")

    app = Starlette(
        routes=[
            Route("/starlette", index),
            Route("/starlette-fail", fail),
        ]
    )
    wrapped = starlette_instrument(app, handler=events.append, tracing=False)
    status, body = asyncio.run(_call_asgi(wrapped, "/starlette"))
    failure = False
    try:
        asyncio.run(_call_asgi(wrapped, "/starlette-fail"))
    except RuntimeError:
        failure = True
    return status == 200 and body == b"ok" and failure


if __name__ == "__main__":
    raise SystemExit(main())
