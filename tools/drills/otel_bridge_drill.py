import json

from strelton.otel_bridge import OTelBridge, OTelError, to_otel_span


def main() -> int:
    checks: dict[str, bool] = {}
    span = {
        "trace_id": "A" * 32,
        "span_id": "B" * 16,
        "parent_span_id": "C" * 16,
        "name": "GET /users",
        "op": "server",
        "start_time": 1.5,
        "end_time": 1.75,
        "status": "error",
        "status_message": "boom",
        "attributes": {"http.method": "GET"},
        "links": [
            {
                "trace_id": "D" * 32,
                "span_id": "E" * 16,
                "attributes": {"link": True},
            }
        ],
    }
    payload = to_otel_span(span, resource={"service.name": "api"})
    checks["convert"] = (
        payload["trace_id"] == "a" * 32
        and payload["span_id"] == "b" * 16
        and payload["parent_span_id"] == "c" * 16
        and payload["kind"] == "SPAN_KIND_SERVER"
        and payload["start_time_unix_nano"] == 1_500_000_000
        and payload["end_time_unix_nano"] == 1_750_000_000
        and payload["status"]["code"] == "STATUS_CODE_ERROR"
        and payload["status"]["message"] == "boom"
        and payload["attributes"] == {"http.method": "GET"}
        and payload["links"][0]["span_id"] == "e" * 16
        and payload["resource"] == {"service.name": "api"}
    )
    exported = []
    bridge = OTelBridge(exporter=exported.append, resource={"service.name": "api"})
    first = bridge.export(span)
    second = bridge.export({"bad": True})
    checks["bridge"] = (
        first is not None
        and second is None
        and len(exported) == 1
        and bridge.stats() == {"exported": 1, "failed": 1}
    )
    checks["many"] = len(bridge.export_many([span, span])) == 2

    class SpanObject:
        def to_dict(self):
            return span

    checks["object"] = to_otel_span(SpanObject())["name"] == "GET /users"
    checks["internal"] = (
        to_otel_span({**span, "op": "unknown"})["kind"] == "SPAN_KIND_INTERNAL"
    )
    checks["no_parent"] = (
        to_otel_span({**span, "parent_span_id": ""})["parent_span_id"] is None
    )
    try:
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import SimpleSpanProcessor
        from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
            InMemorySpanExporter,
        )
    except ImportError:
        checks["otel_sdk"] = False
    else:
        memory = InMemorySpanExporter()
        provider = TracerProvider()
        provider.add_span_processor(SimpleSpanProcessor(memory))
        sdk_bridge = OTelBridge(
            otel_tracer=provider.get_tracer("strelton-drill"),
            resource={"service.name": "api"},
        )
        checks["otel_sdk"] = sdk_bridge.export(span) is not None
        finished = memory.get_finished_spans()
        checks["otel_sdk_span"] = (
            len(finished) == 1
            and finished[0].name == "GET /users"
            and finished[0].attributes["http.method"] == "GET"
            and finished[0].status.status_code.name == "ERROR"
        )
        provider.shutdown()

    checks["invalid"] = all(
        (
            _raises(lambda: to_otel_span({**span, "trace_id": "short"})),
            _raises(lambda: to_otel_span({**span, "span_id": "zz" * 8})),
            _raises(lambda: to_otel_span({**span, "start_time": "nope"})),
            _raises(
                lambda: to_otel_span(
                    {
                        **span,
                        "links": [{"trace_id": "x", "span_id": "y"}],
                    }
                )
            ),
            _raises(lambda: to_otel_span("not a span")),
        )
    )
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _raises(function) -> bool:
    try:
        function()
    except OTelError:
        return True
    return False


if __name__ == "__main__":
    raise SystemExit(main())
