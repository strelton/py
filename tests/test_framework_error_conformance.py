"""Real-framework conformance: a raising route yields exactly one error event,
the response is unchanged, and an expected 404 yields no error event."""

from __future__ import annotations

import asyncio
import io

import pytest


def _dsn() -> str:
    return "https://bra_test_" + "f" * 24 + "@localhost/1"


@pytest.fixture()
def events():
    import strelton

    captured: list[dict] = []
    strelton.init(
        dsn=_dsn(),
        dry_run=True,
        handler=captured.append,
        tracing=False,
        environment="test",
        release="test",
    )
    try:
        yield captured
    finally:
        strelton.close(1.0)


def _errors(events: list[dict]) -> list[dict]:
    return [
        event
        for event in events
        if event.get("event_type") == "exception" or event.get("exception")
    ]


def _wsgi(app, path: str) -> int:
    from wsgiref.util import setup_testing_defaults

    environ = {
        "REQUEST_METHOD": "GET",
        "PATH_INFO": path,
        "wsgi.input": io.BytesIO(b""),
    }
    setup_testing_defaults(environ)
    status = {}

    def start_response(value, headers, exc_info=None):
        status["value"] = value

    body = b"".join(app(environ, start_response))
    assert body is not None
    return int(status["value"].split()[0])


def _asgi(app, path: str) -> int:
    httpx = pytest.importorskip("httpx")

    async def run() -> int:
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return (await client.get(path)).status_code

    return asyncio.run(run())


def test_django_native_signal(events):
    django = pytest.importorskip("django")
    from django.conf import settings

    if not settings.configured:
        settings.configure(
            DEBUG=False,
            ALLOWED_HOSTS=["*"],
            ROOT_URLCONF=__name__,
            SECRET_KEY="test",
            MIDDLEWARE=[],
        )
        django.setup()
    from django.core.wsgi import get_wsgi_application
    from django.http import Http404
    from django.urls import path

    def boom(request):
        raise RuntimeError("boom")

    def missing(request):
        raise Http404("nope")

    globals()["urlpatterns"] = [path("boom", boom), path("missing", missing)]
    from strelton.integrations.frameworks import django_instrument

    app = django_instrument(get_wsgi_application(), handler=events.append, tracing=False)
    assert _wsgi(app, "/boom") == 500
    assert len(_errors(events)) == 1
    events.clear()
    assert _wsgi(app, "/missing") == 404
    assert _errors(events) == []


def test_flask_native_signal(events):
    pytest.importorskip("flask")
    from flask import Flask, abort

    from strelton.integrations.frameworks import flask_instrument

    app = Flask(__name__)

    @app.route("/boom")
    def boom():
        raise RuntimeError("boom")

    @app.route("/missing")
    def missing():
        abort(404)

    app = flask_instrument(app, handler=events.append, tracing=False)
    assert _wsgi(app, "/boom") == 500
    assert len(_errors(events)) == 1
    events.clear()
    assert _wsgi(app, "/missing") == 404
    assert _errors(events) == []


def test_fastapi_middleware(events):
    pytest.importorskip("fastapi")
    from fastapi import FastAPI

    from strelton.integrations.frameworks import fastapi_instrument

    app = FastAPI()

    @app.get("/boom")
    def boom():
        raise RuntimeError("boom")

    @app.get("/missing")
    def missing():
        raise RuntimeError("missing")

    app = fastapi_instrument(app, handler=events.append, tracing=False)
    assert _asgi(app, "/boom") == 500
    assert len(_errors(events)) == 1


def test_starlette_middleware(events):
    pytest.importorskip("starlette")
    from starlette.applications import Starlette
    from starlette.responses import PlainTextResponse
    from starlette.routing import Route

    from strelton.integrations.frameworks import starlette_instrument

    async def boom(request):
        raise RuntimeError("boom")

    async def missing(request):
        return PlainTextResponse("nope", status_code=404)

    app = Starlette(routes=[Route("/boom", boom), Route("/missing", missing)])
    app = starlette_instrument(app, handler=events.append, tracing=False)
    assert _asgi(app, "/boom") == 500
    assert len(_errors(events)) == 1
    events.clear()
    assert _asgi(app, "/missing") == 404
    assert _errors(events) == []


def test_bottle_plugin(events):
    bottle = pytest.importorskip("bottle")

    from strelton.integrations.frameworks import bottle_instrument

    app = bottle.Bottle()

    @app.route("/boom")
    def boom():
        raise RuntimeError("boom")

    @app.route("/missing")
    def missing():
        bottle.abort(404, "nope")

    app = bottle_instrument(app, handler=events.append, tracing=False)
    assert _wsgi(app, "/boom") == 500
    assert len(_errors(events)) == 1
    events.clear()
    assert _wsgi(app, "/missing") == 404
    assert _errors(events) == []


def test_falcon_error_handler(events):
    falcon = pytest.importorskip("falcon")
    from strelton.integrations.frameworks import falcon_instrument

    app = falcon.App()

    class Boom:
        def on_get(self, request, response):
            raise RuntimeError("boom")

    class Missing:
        def on_get(self, request, response):
            raise falcon.HTTPNotFound()

    app.add_route("/boom", Boom())
    app.add_route("/missing", Missing())
    app = falcon_instrument(app, handler=events.append, tracing=False)
    assert _wsgi(app, "/boom") == 500
    assert len(_errors(events)) == 1
    events.clear()
    assert _wsgi(app, "/missing") == 404
    assert _errors(events) == []


def test_quart_signal(events):
    pytest.importorskip("quart")
    from quart import Quart, abort

    from strelton.integrations.frameworks import quart_instrument

    app = Quart("conformance")

    @app.route("/boom")
    async def boom():
        raise RuntimeError("boom")

    @app.route("/missing")
    async def missing():
        abort(404)

    app = quart_instrument(app, handler=events.append, tracing=False)
    assert _asgi(app, "/boom") == 500
    assert len(_errors(events)) == 1
    events.clear()
    assert _asgi(app, "/missing") == 404
    assert _errors(events) == []


def test_litestar_after_exception(events):
    pytest.importorskip("litestar")
    from litestar import Litestar, get
    from litestar.exceptions import NotFoundException

    from strelton.integrations.frameworks import litestar_instrument

    @get("/boom")
    async def boom() -> str:
        raise RuntimeError("boom")

    @get("/missing")
    async def missing() -> str:
        raise NotFoundException()

    app = Litestar([boom, missing])
    app = litestar_instrument(app, handler=events.append, tracing=False)
    assert _asgi(app, "/boom") == 500
    assert len(_errors(events)) == 1
    events.clear()
    assert _asgi(app, "/missing") == 404
    assert _errors(events) == []


def test_aiohttp_middleware_skips_expected_http(events):
    pytest.importorskip("aiohttp")
    from aiohttp import web
    from aiohttp.test_utils import TestClient, TestServer

    from strelton.integrations.frameworks import aiohttp_middleware

    async def boom(request):
        raise RuntimeError("boom")

    async def missing(request):
        raise web.HTTPNotFound()

    async def run():
        app = web.Application(
            middlewares=[aiohttp_middleware(handler=events.append, tracing=False)]
        )
        app.router.add_get("/boom", boom)
        app.router.add_get("/missing", missing)
        async with TestClient(TestServer(app)) as client:
            return (await client.get("/boom")).status, (
                await client.get("/missing")
            ).status

    assert asyncio.run(run()) == (500, 404)
    assert len(_errors(events)) == 1


def test_tornado_native_hook(events):
    pytest.importorskip("tornado")
    import tornado.httpclient
    import tornado.httpserver
    import tornado.web

    from strelton.integrations.frameworks import install_tornado

    class Boom(tornado.web.RequestHandler):
        async def get(self):
            raise RuntimeError("boom")

    class Missing(tornado.web.RequestHandler):
        async def get(self):
            raise tornado.web.HTTPError(404)

    install_tornado()
    app = tornado.web.Application([("/boom", Boom), ("/missing", Missing)])

    async def run():
        server = tornado.httpserver.HTTPServer(app)
        server.listen(0, address="127.0.0.1")
        port = next(iter(server._sockets.values())).getsockname()[1]
        client = tornado.httpclient.AsyncHTTPClient()
        first = await client.fetch(f"http://127.0.0.1:{port}/boom", raise_error=False)
        second = await client.fetch(
            f"http://127.0.0.1:{port}/missing", raise_error=False
        )
        server.stop()
        return first.code, second.code

    assert asyncio.run(run()) == (500, 404)
    assert len(_errors(events)) == 1


def test_blacksheep_exception_handler(events):
    pytest.importorskip("blacksheep")
    from blacksheep import Application

    from strelton.integrations.frameworks import blacksheep_instrument

    app = Application()

    @app.router.get("/boom")
    async def boom():
        raise RuntimeError("boom")

    app = blacksheep_instrument(app, handler=events.append, tracing=False)
    assert _asgi(app, "/boom") == 500
    assert len(_errors(events)) == 1
    events.clear()
    assert _asgi(app, "/missing") == 404
    assert _errors(events) == []


def test_sanic_exception_handler(events):
    pytest.importorskip("sanic")
    pytest.importorskip("sanic_testing")
    from sanic import Sanic

    from strelton.integrations.frameworks import sanic_instrument

    app = Sanic("conformance")

    @app.get("/boom")
    async def boom(request):
        raise RuntimeError("boom")

    @app.get("/missing")
    async def missing(request):
        from sanic.exceptions import NotFound

        raise NotFound("nope")

    sanic_instrument(app, handler=events.append, tracing=False)
    _, response = app.test_client.get("/boom")
    assert response.status == 500
    assert len(_errors(events)) == 1
    events.clear()
    _, response = app.test_client.get("/missing")
    assert response.status == 404
    assert _errors(events) == []
