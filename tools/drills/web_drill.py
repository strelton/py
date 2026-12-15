import asyncio
import io
import json

from strelton.integrations.web import _status_code, _wsgi_trace_headers
from strelton.web import asgi_middleware, wsgi_middleware

events = []


def handler(event):
    events.append(event)


def wsgi_ok(environ, start_response):
    start_response("201 Created", [("Content-Type", "text/plain")])
    return [b"ok"]


def wsgi_fail(environ, start_response):
    raise ValueError("wsgi boom")


async def asgi_ok(scope, receive, send):
    await send({"type": "http.response.start", "status": 204, "headers": []})
    await send({"type": "http.response.body", "body": b""})


async def asgi_fail(scope, receive, send):
    raise ValueError("asgi boom")


async def asgi_lifespan(scope, receive, send):
    await send({"type": "lifespan.startup.complete"})
    await receive()
    await send({"type": "lifespan.shutdown.complete"})


def main() -> int:
    body = io.BytesIO(b"secret-body")
    environ = {
        "REQUEST_METHOD": "POST",
        "SCRIPT_NAME": "/api",
        "PATH_INFO": "/orders/123",
        "QUERY_STRING": "token=secret",
        "wsgi.input": body,
    }
    statuses = []

    def start_response(status, headers, exc_info=None):
        statuses.append(status)
        return lambda data: None

    wsgi = wsgi_middleware(wsgi_ok, handler=handler, framework="flask")
    result = wsgi(environ, start_response)
    body_untouched = body.tell() == 0
    wsgi_event = events[-1]
    try:
        failing = wsgi_middleware(wsgi_fail, handler=handler)
        failing(
            {
                "REQUEST_METHOD": "GET",
                "PATH_INFO": "/fail",
                "wsgi.input": io.BytesIO(b""),
            },
            start_response,
        )
        failed_raised = False
    except ValueError:
        failed_raised = True
    fail_event = events[-1]

    async def run_asgi() -> list:
        sent = []

        async def send(message):
            sent.append(message)

        async def receive():
            raise AssertionError("receive must not be called")

        scope = {
            "type": "http",
            "method": "GET",
            "path": "/health",
            "query_string": b"token=secret",
        }
        app = asgi_middleware(asgi_ok, handler=handler, framework="fastapi")
        await app(scope, receive, send)
        return sent

    sent = asyncio.run(run_asgi())
    asgi_event = events[-1]

    async def run_asgi_fail() -> bool:
        async def send(message):
            return None

        async def receive():
            return None

        app = asgi_middleware(asgi_fail, handler=handler)
        try:
            await app(
                {"type": "http", "method": "POST", "path": "/boom"},
                receive,
                send,
            )
        except ValueError:
            return True
        return False

    asgi_failed = asyncio.run(run_asgi_fail())
    asgi_fail_event = events[-1]

    async def run_lifespan() -> None:
        async def send(message):
            return None

        async def receive():
            return {"type": "lifespan.shutdown"}

        app = asgi_middleware(asgi_lifespan, handler=handler)
        await app({"type": "lifespan"}, receive, send)

    before_lifespan = len(events)
    asyncio.run(run_lifespan())
    lifespan_event = events[-1] if len(events) > before_lifespan else {}
    lifespan_captured = (
        lifespan_event.get("type") == "lifespan"
        and lifespan_event.get("phase") == "shutdown"
        and lifespan_event.get("status") == 200
    )

    def broken_handler(event):
        raise RuntimeError("handler")

    isolated = wsgi_middleware(wsgi_ok, handler=broken_handler)(
        {
            "REQUEST_METHOD": "GET",
            "PATH_INFO": "/isolated",
            "wsgi.input": io.BytesIO(b""),
        },
        start_response,
    )

    def wsgi_int_status(environ, start_response):
        start_response(202, [])
        return [b"ok"]

    int_status_events = []
    wsgi_middleware(wsgi_int_status, handler=int_status_events.append)(
        {
            "REQUEST_METHOD": "GET",
            "PATH_INFO": "/accepted",
            "wsgi.input": io.BytesIO(b""),
        },
        start_response,
    )
    checks = {
        "wsgi_status": wsgi_event["status"] == 201
        and statuses[0] == "201 Created",
        "wsgi_method": wsgi_event["method"] == "POST",
        "wsgi_path": wsgi_event["path"] == "/api/orders/123",
        "wsgi_framework": wsgi_event["framework"] == "flask",
        "request_id": len(wsgi_event["request_id"]) == 32,
        "body_untouched": body_untouched,
        "no_query": "token=secret" not in json.dumps(wsgi_event),
        "wsgi_error": failed_raised
        and fail_event.get("exception", {}).get("type") == "ValueError",
        "asgi_status": asgi_event["status"] == 204,
        "asgi_method": asgi_event["method"] == "GET",
        "asgi_path": asgi_event["path"] == "/health",
        "asgi_framework": asgi_event["framework"] == "fastapi",
        "asgi_messages": len(sent) == 2,
        "asgi_no_query": "token=secret" not in json.dumps(asgi_event),
        "asgi_error": asgi_failed
        and asgi_fail_event.get("exception", {}).get("type") == "ValueError",
        "lifespan": lifespan_captured,
        "isolated": result == [b"ok"] and isolated == [b"ok"],
        "int_status": int_status_events[-1]["status"] == 202
        and _status_code(None) == 0,
        "wsgi_sentry_trace": _wsgi_trace_headers(
            {"HTTP_SENTRY_TRACE": "trace-value"}
        ).get("sentry-trace")
        == "trace-value",
        "json": isinstance(json.dumps(events), str),
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
