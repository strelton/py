import asyncio
import contextlib
import http.client
import importlib
import importlib.util
import json
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from typing import Any

import strelton
from strelton.config import Config
from strelton.core.breadcrumbs import clear_breadcrumbs, get_breadcrumbs
from strelton.observability.tracing import (
    _finish_http_span,
    _inject_propagation,
    _safe_url,
    _start_http_span,
)
from strelton.tracing import (
    configure_tracing,
    continue_trace,
    current_span,
    instrument_http,
    propagation_headers,
    set_span_sink,
    start_span,
    start_transaction,
    trace,
)
from strelton.web import ASGIMiddleware, WSGIMiddleware


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.server.seen.append(
            {
                "path": self.path,
                "traceparent": self.headers.get("traceparent", ""),
                "b3": self.headers.get("b3", ""),
            }
        )
        status = 503 if self.path.startswith("/fail") else 200
        if self.path.startswith("/chunked"):
            self.send_response(status)
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            for _ in range(3):
                chunk = b"x" * 100
                self.wfile.write(f"{len(chunk):x}\r\n".encode() + chunk + b"\r\n")
                self.wfile.flush()
                time.sleep(0.1)
            self.wfile.write(b"0\r\n\r\n")
            return
        self.send_response(status)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, fmt: str, *args: object) -> None:
        return


def main() -> int:
    spans: list[dict[str, Any]] = []
    configure_tracing(True, 1.0)
    set_span_sink(spans.append)
    patched = instrument_http()
    with start_transaction(
        "root",
        op="test",
        attributes={"service": "checkout"},
    ) as root:
        with start_span("child", op="db") as child:
            child.set_attribute("db.system", "sqlite")
            child.add_link("a" * 32, "b" * 16, {"rel": "follows"})
            child.set_status("ok")
        after_child = current_span() is root
    child_dict = child.to_dict()
    core_ok = (
        len(root.trace_id) == 32
        and len(root.span_id) == 16
        and child.trace_id == root.trace_id
        and child.parent_span_id == root.span_id
        and child_dict["links"][0]["trace_id"] == "a" * 32
        and child_dict["status"] == "ok"
        and root.to_dict()["type"] == "span"
        and after_child
        and isinstance(json.dumps(child_dict), str)
    )
    incoming_trace = "1" * 32
    incoming_parent = "2" * 16
    context = continue_trace(
        {
            "traceparent": f"00-{incoming_trace}-{incoming_parent}-01",
            "tracestate": "vendor=abc",
            "baggage": "user=42,plan%20tier=gold",
        }
    )
    b3_context = continue_trace({"b3": f"{'3' * 32}-{'4' * 16}-1"})
    x_b3_context = continue_trace(
        {
            "X-B3-TraceId": "5" * 32,
            "X-B3-SpanId": "6" * 16,
            "X-B3-Sampled": "0",
        }
    )
    invalid_context = continue_trace({"traceparent": "00-xyz"})
    combined_context = continue_trace(
        {
            "traceparent": (
                f"00-{incoming_trace}-{incoming_parent}-01,"
                f"00-{'0' * 32}-{'0' * 16}-00"
            )
        }
    )
    leading_context = continue_trace(
        {"traceparent": f",00-{incoming_trace}-{incoming_parent}-01"}
    )
    sentry_context = continue_trace(
        {
            "sentry-trace": f"{'7' * 32}-{'8' * 16}-0",
            "traceparent": f"00-{incoming_trace}-{incoming_parent}-01",
        }
    )
    context_ok = (
        context is not None
        and context.trace_id == incoming_trace
        and context.parent_span_id == incoming_parent
        and context.sampled is True
        and context.baggage.get("plan tier") == "gold"
        and b3_context is not None
        and b3_context.trace_id == "3" * 32
        and x_b3_context is not None
        and x_b3_context.sampled is False
        and invalid_context is None
        and combined_context is not None
        and combined_context.trace_id == incoming_trace
        and combined_context.parent_span_id == incoming_parent
        and leading_context is not None
        and leading_context.trace_id == incoming_trace
        and sentry_context is not None
        and sentry_context.trace_id == "7" * 32
        and sentry_context.parent_span_id == "8" * 16
        and sentry_context.sampled is False
    )
    with start_transaction("continued", trace_context=context) as continued:
        headers = propagation_headers(continued)
        continued_parent = continued.parent_span_id
    propagation_ok = (
        continued_parent == incoming_parent
        and headers["sentry-trace"].startswith(
            f"{incoming_trace}-{continued.span_id}-1"
        )
        and headers["traceparent"].startswith(
            f"00-{incoming_trace}-{continued.span_id}-01"
        )
        and headers["b3"].startswith(f"{incoming_trace}-{continued.span_id}-1")
        and "user=42" in headers.get("baggage", "")
        and continue_trace(
            {
                "traceparent": headers["traceparent"],
                "baggage": headers.get("baggage", ""),
            }
        )
        is not None
        and continue_trace(
            {
                "traceparent": headers["traceparent"],
                "baggage": headers.get("baggage", ""),
            }
        ).baggage
        == continued.baggage
    )
    signed_span = start_span("signed-headers", op="test", bind=False)
    signed_span.baggage["sentry-trace_id"] = "b" * 32
    signed = _inject_propagation(
        {
            "Authorization": (
                "AWS4-HMAC-SHA256 Credential=test/20260101/eu-west-1/sqs/aws4_request, "
                "SignedHeaders=baggage;traceparent;b3, Signature=abc"
            ),
            "baggage": "vendor=value",
            "traceparent": "existing-trace",
        },
        signed_span,
    )
    existing_sentry_baggage = _inject_propagation(
        {"baggage": "vendor=value,sentry-trace_id=existing"},
        signed_span,
    )
    existing_sentry_trace = _inject_propagation(
        {"sentry-trace": "existing-trace", "baggage": "vendor=value"},
        signed_span,
    )
    signed_span.finish()
    signed_ok = (
        signed["baggage"] == "vendor=value"
        and signed["traceparent"] == "existing-trace"
        and "b3" not in signed
        and existing_sentry_baggage["baggage"]
        == "vendor=value,sentry-trace_id=existing"
        and existing_sentry_trace["sentry-trace"] == "existing-trace"
    )

    @trace("decorated")
    def decorated() -> int:
        return 7

    @trace("async-decorated")
    async def async_decorated() -> int:
        return 8

    decorated_ok = (
        decorated() == 7
        and asyncio.run(async_decorated()) == 8
        and any(span["name"] == "decorated" for span in spans)
        and any(span["name"] == "async-decorated" for span in spans)
    )

    def wsgi_app(environ: dict[str, Any], start_response: Any) -> list[bytes]:
        start_response("201 Created", [("Content-Type", "text/plain")])
        return [b"ok"]

    wsgi_events: list[dict[str, Any]] = []
    wsgi = WSGIMiddleware(wsgi_app, handler=wsgi_events.append, tracing=True)
    wsgi(
        {
            "REQUEST_METHOD": "GET",
            "PATH_INFO": "/users/1",
            "HTTP_TRACEPARENT": f"00-{incoming_trace}-{incoming_parent}-01",
        },
        lambda status, headers, exc_info=None: None,
    )
    wsgi_span = [
        span
        for span in spans
        if span["op"] == "http.server" and span["name"] == "GET /users/1"
    ][-1]
    wsgi_ok = (
        wsgi_span["trace_id"] == incoming_trace
        and wsgi_span["parent_span_id"] == incoming_parent
        and wsgi_span["status"] == "ok"
        and wsgi_span["attributes"]["http.status_code"] == 201
        and wsgi_span["attributes"]["http.response.status_code"] == 201
        and wsgi_events[-1]["status"] == 201
    )

    async def asgi_app(
        scope: dict[str, Any],
        receive: Any,
        send: Any,
    ) -> None:
        await send({"type": "http.response.start", "status": 204})
        await send({"type": "http.response.body", "body": b""})

    asgi_events: list[dict[str, Any]] = []
    asgi = ASGIMiddleware(asgi_app, handler=asgi_events.append, tracing=True)
    asyncio.run(
        asgi(
            {
                "type": "http",
                "method": "GET",
                "path": "/items/9",
                "route": "/items/{id}",
                "headers": [
                    (
                        b"traceparent",
                        f"00-{incoming_trace}-{incoming_parent}-01".encode(),
                    )
                ],
            },
            lambda: None,
            lambda message: asyncio.sleep(0),
        )
    )
    asgi_span = [
        span
        for span in spans
        if span["op"] == "http.server"
        and span["name"] == "GET /items/{id}"
    ][-1]
    asgi_ok = (
        asgi_span["trace_id"] == incoming_trace
        and asgi_span["parent_span_id"] == incoming_parent
        and asgi_span["status"] == "ok"
        and asgi_span["attributes"]["http.status_code"] == 204
        and asgi_span["attributes"]["http.response.status_code"] == 204
        and asgi_span["attributes"]["http.route"] == "/items/{id}"
        and asgi_events[-1]["status"] == 204
    )

    def boom(environ: dict[str, Any], start_response: Any) -> list[bytes]:
        raise ValueError("boom")

    error_events: list[dict[str, Any]] = []
    error_wsgi = WSGIMiddleware(boom, handler=error_events.append, tracing=True)
    with contextlib.suppress(ValueError):
        error_wsgi(
            {"REQUEST_METHOD": "GET", "PATH_INFO": "/boom"},
            lambda status, headers, exc_info=None: None,
        )
    error_span = [
        span
        for span in spans
        if span["op"] == "http.server" and span["name"] == "GET /boom"
    ][-1]
    error_ok = (
        error_span["status"] == "error"
        and error_events[-1]["exception"]["type"] == "ValueError"
    )

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.seen = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        with start_transaction("http-root") as http_root:
            with urllib.request.urlopen(f"{base}/users/1?token=secret") as response:
                urllib_body = response.read()
            connection = http.client.HTTPConnection(
                "127.0.0.1", server.server_address[1]
            )
            connection.request("GET", "/items/2")
            response = connection.getresponse()
            client_body = response.read()
            response.close()
            connection.close()
            failed = http.client.HTTPConnection(
                "127.0.0.1", server.server_address[1]
            )
            failed.request("GET", "/fail")
            failed_response = failed.getresponse()
            failed_response.read()
            failed_response.close()
            failed.close()
            chunked = http.client.HTTPConnection(
                "127.0.0.1", server.server_address[1]
            )
            chunked.request("GET", "/chunked")
            chunked_response = chunked.getresponse()
            chunked_body = chunked_response.read()
            chunked_response.close()
            chunked.close()
        urllib_span = [
            span for span in spans if span["name"] == f"GET {base}/users/1"
        ][-1]
        client_span = [
            span for span in spans if span["name"] == f"GET {base}/items/2"
        ][-1]
        failed_span = [
            span for span in spans if span["name"] == f"GET {base}/fail"
        ][-1]
        chunked_span = [
            span for span in spans if span["name"] == f"GET {base}/chunked"
        ][-1]
        http_ok = (
            urllib_body == b"ok"
            and client_body == b"ok"
            and chunked_body == b"x" * 300
            and chunked_span["duration_ms"] >= 250
            and urllib_span["parent_span_id"] == http_root.span_id
            and urllib_span["status"] == "ok"
            and urllib_span["attributes"]["http.status_code"] == 200
            and urllib_span["attributes"]["http.response.status_code"] == 200
            and "secret" not in json.dumps(urllib_span)
            and client_span["status"] == "ok"
            and client_span["attributes"]["http.status_code"] == 200
            and client_span["attributes"]["http.response.status_code"] == 200
            and failed_span["status"] == "error"
            and failed_span["attributes"]["http.status_code"] == 503
            and failed_span["attributes"]["http.response.status_code"] == 503
            and server.seen[-3]["traceparent"].startswith("00-")
            and bool(server.seen[-2]["b3"])
        )
        clear_breadcrumbs()
        crumb_span = _start_http_span("GET", "http://example.test/crumb")
        _finish_http_span(
            crumb_span,
            "GET",
            "http://example.test/crumb",
            response=SimpleNamespace(status_code=200),
        )
        http_crumbs = [
            crumb for crumb in get_breadcrumbs() if crumb.get("category") == "http"
        ]
        breadcrumb_ok = len(http_crumbs) == 1
        clear_breadcrumbs()
        safe_url_ok = (
            _safe_url("http://[::1]:8080/path?token=secret")
            == "http://[::1]:8080/path"
            and _safe_url("http://example.test:bad/path?token=secret")
            == "http://example.test/path"
        )
        optional_ok = True
        available = all(
            importlib.util.find_spec(name) is not None
            for name in ("requests", "urllib3", "httpx", "aiohttp")
        )
        if available:
            requests = importlib.import_module("requests")
            urllib3 = importlib.import_module("urllib3")
            httpx = importlib.import_module("httpx")
            aiohttp = importlib.import_module("aiohttp")
            instrument_http()
            with start_transaction("optional-root") as optional_root:
                requests.get(f"{base}/requests", timeout=5).close()
                urllib3.PoolManager().request("GET", f"{base}/urllib3")
                with httpx.Client() as client:
                    client.get(f"{base}/httpx")

                async def aiohttp_get() -> None:
                    async with aiohttp.ClientSession() as session, session.get(
                        f"{base}/aiohttp"
                    ) as response:
                        await response.read()

                asyncio.run(aiohttp_get())
                optional_ok = (
                    current_span() is optional_root
                    and all(
                        sum(
                            1
                            for span in spans
                            if span["name"] == f"GET {base}/{name}"
                        )
                        == 1
                        for name in ("requests", "urllib3", "httpx", "aiohttp")
                    )
                )
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
    from ingest.simulator import IngestServer

    ingest = IngestServer().start()
    try:
        facade_events: list[dict[str, Any]] = []
        facade_dsn = f"http://bra_test_{'f' * 24}@127.0.0.1:{ingest.port}/demo"
        facade_init = strelton.init(
            dsn=facade_dsn,
            mode="inline",
            tracing=True,
            traces_sample_rate=1.0,
            handler=facade_events.append,
        )
        with strelton.start_transaction("facade-root") as facade_span:
            facade_span.set_status("ok")
        strelton.flush(2.0)
        strelton.close()
        facade_ok = (
            facade_init
            and any(
                event.get("event_type") == "span"
                and event.get("name") == "facade-root"
                for event in facade_events
            )
            and len(ingest.requests()) == 1
        )
    finally:
        ingest.stop()
    set_span_sink(spans.append)
    config = Config.from_environment(
        {
            "STRELTON_DSN": f"https://bra_test_{'e' * 24}@ingest.strelton.io/demo",
            "STRELTON_TRACING": "1",
            "STRELTON_TRACES_SAMPLE_RATE": "0.25",
        }
    )
    config_ok = (
        config.tracing_enabled
        and config.traces_sample_rate == 0.25
        and config.redacted()["tracing_enabled"] is True
        and config.redacted()["traces_sample_rate"] == 0.25
    )
    configure_tracing(False)
    with start_transaction("disabled") as disabled:
        disabled_ok = current_span() is None
    disabled_ok = (
        disabled_ok
        and disabled.sampled is False
        and disabled.to_dict()["type"] == "span"
    )
    configure_tracing(True, 1.0)
    configure_tracing(
        True,
        1.0,
        sampler=lambda _context: (_ for _ in ()).throw(RuntimeError("sampler")),
    )
    with start_transaction("sampler-fallback") as sampler_fallback:
        sampler_fallback_ok = sampler_fallback.sampled is True
    configure_tracing(True, 1.0)
    checks = {
        "core": core_ok,
        "sampler_fallback": sampler_fallback_ok,
        "context": context_ok,
        "propagation": propagation_ok,
        "signed_headers": signed_ok,
        "decorators": decorated_ok,
        "wsgi": wsgi_ok,
        "asgi": asgi_ok,
        "error": error_ok,
        "http": http_ok,
        "breadcrumb": breadcrumb_ok,
        "safe_url": safe_url_ok,
        "optional": optional_ok,
        "patched": "http.client" in patched,
        "config": config_ok,
        "disabled": disabled_ok,
        "facade": facade_ok,
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
