import asyncio
import io
import json
from types import SimpleNamespace
from wsgiref.util import setup_testing_defaults

from ingest.simulator import IngestServer

from strelton.relay import (
    Relay,
    RelayASGI,
    RelayConfig,
    RelayWSGI,
    django_view,
    fastapi_router,
    flask_blueprint,
    starlette_route,
)

KEY = "bra_test_" + "t" * 24
ORIGIN = "https://app.example"


def main() -> int:
    checks: dict[str, bool] = {}
    server = IngestServer().start()
    try:
        config = RelayConfig(
            f"http://{KEY}@127.0.0.1:{server.port}/demo",
            allowed_origins=(ORIGIN,),
            rate_limit=2,
            rate_window=60.0,
        )
        relay = Relay(config)
        headers = {
            "origin": ORIGIN,
            "cookie": "session=secret",
            "authorization": "Bearer secret",
            "content-type": "application/json",
        }
        status, payload = relay.handle("POST", headers, b'{"event":"direct"}', "10.0.0.1")
        checks["direct"] = status == 202 and payload.get("accepted") is True
        checks["origin"] = relay.handle(
            "POST", {"origin": "https://evil.example"}, b"{}", "10.0.0.2"
        )[0] == 403
        checks["method"] = relay.handle("GET", headers, b"", "10.0.0.3")[0] == 405
        checks["size"] = relay.handle(
            "POST", headers, b"x" * (config.max_bytes + 1), "10.0.0.4"
        )[0] == 413
        checks["empty"] = relay.handle("POST", headers, b"", "10.0.0.5")[0] == 400
        checks["rate"] = (
            relay.handle("POST", headers, b"{}", "10.0.0.6")[0] == 202
            and relay.handle("POST", headers, b"{}", "10.0.0.6")[0] == 202
            and relay.handle("POST", headers, b"{}", "10.0.0.6")[0] == 429
        )
        checks["headers"] = _headers_clean(server.requests()[-1])

        checks["asgi"] = _asgi(config, server)
        checks["wsgi"] = _wsgi(config, server)
        checks["flask"] = _flask(config, server)
        checks["fastapi"] = _fastapi(config, server)
        checks["starlette"] = _starlette(config, server)
        checks["django"] = _django(config, server)
        checks["forwarded"] = len(server.requests()) >= 9
    finally:
        server.stop()
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _headers_clean(entry: dict) -> bool:
    headers = {key.lower(): value for key, value in entry.get("headers", {}).items()}
    return (
        headers.get("x-strelton-relay") == "1"
        and headers.get("x-strelton-key") == "[Filtered]"
        and "cookie" not in headers
        and "authorization" not in headers
    )


def _asgi(config: RelayConfig, server: IngestServer) -> bool:
    app = RelayASGI(config)
    sent: list[dict] = []

    async def receive():
        return {"type": "http.request", "body": b'{"event":"asgi"}', "more_body": False}

    async def send(message):
        sent.append(message)

    asyncio.run(
        app(
            {
                "type": "http",
                "method": "POST",
                "headers": [(b"origin", ORIGIN.encode()), (b"content-type", b"application/json")],
                "client": ("10.0.1.1", 1234),
            },
            receive,
            send,
        )
    )
    return sent[0]["status"] == 202 and sent[1]["body"] == b'{"accepted": true}'


def _wsgi(config: RelayConfig, server: IngestServer) -> bool:
    app = RelayWSGI(config)
    environ: dict = {}
    setup_testing_defaults(environ)
    environ.update(
        {
            "REQUEST_METHOD": "POST",
            "HTTP_ORIGIN": ORIGIN,
            "CONTENT_TYPE": "application/json",
            "CONTENT_LENGTH": str(len(b'{"event":"wsgi"}')),
            "wsgi.input": io.BytesIO(b'{"event":"wsgi"}'),
            "REMOTE_ADDR": "10.0.2.1",
        }
    )
    captured: list[str] = []

    def start_response(status, headers):
        captured.append(status)

    body = b"".join(app(environ, start_response))
    return captured[0].startswith("202") and b"accepted" in body


def _flask(config: RelayConfig, server: IngestServer) -> bool:
    from flask import Flask

    app = Flask(__name__)
    app.register_blueprint(flask_blueprint(config))
    response = app.test_client().post(
        "/strelton/relay",
        data=b'{"event":"flask"}',
        headers={"Origin": ORIGIN, "Content-Type": "application/json"},
        environ_base={"REMOTE_ADDR": "10.0.3.1"},
    )
    return response.status_code == 202


def _fastapi(config: RelayConfig, server: IngestServer) -> bool:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    app = FastAPI()
    app.include_router(fastapi_router(config))
    response = TestClient(app).post(
        "/strelton/relay",
        content=b'{"event":"fastapi"}',
        headers={"Origin": ORIGIN, "Content-Type": "application/json"},
    )
    return response.status_code == 202


def _starlette(config: RelayConfig, server: IngestServer) -> bool:
    from starlette.applications import Starlette
    from starlette.testclient import TestClient

    app = Starlette(routes=[starlette_route(config)])
    response = TestClient(app).post(
        "/strelton/relay",
        content=b'{"event":"starlette"}',
        headers={"Origin": ORIGIN, "Content-Type": "application/json"},
    )
    return response.status_code == 202


def _django(config: RelayConfig, server: IngestServer) -> bool:
    import django
    from django.conf import settings

    if not settings.configured:
        settings.configure(DEFAULT_CHARSET="utf-8", USE_TZ=True)
        django.setup()

    request = SimpleNamespace(
        method="POST",
        headers={"origin": ORIGIN, "content-type": "application/json"},
        body=b'{"event":"django"}',
        META={"REMOTE_ADDR": "10.0.4.1"},
    )
    response = django_view(config)(request)
    return response.status_code == 202


if __name__ == "__main__":
    raise SystemExit(main())
