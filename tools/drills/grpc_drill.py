import contextlib
import json
from dataclasses import dataclass

from strelton.grpc import GrpcClientInterceptor, GrpcServerInterceptor
from strelton.tracing import configure_tracing, set_span_sink


@dataclass
class Details:
    method: str
    metadata: tuple = ()


class Response:
    def code(self):
        return (0, "ok")


class Handler:
    def unary_unary(self, request, context):
        return "pong"


def main() -> int:
    spans: list[dict] = []
    configure_tracing(True, 1.0)
    set_span_sink(spans.append)
    client = GrpcClientInterceptor()
    seen: dict = {}

    def continuation(details, request):
        seen["metadata"] = dict(details.metadata)
        return Response()

    response = client.intercept_unary_unary(continuation, Details("/svc/Ping"), "ping")
    checks = {
        "client_response": isinstance(response, Response),
        "propagation": seen["metadata"].get("traceparent", "").startswith("00-"),
        "client_span": spans[-1]["name"] == "rpc /svc/Ping"
        and spans[-1]["op"] == "rpc.client",
    }

    server = GrpcServerInterceptor()
    handler = server.intercept_service(
        lambda details: Handler(),
        Details("/svc/Ping", (("traceparent", seen["metadata"]["traceparent"]),)),
    )
    result = handler.unary_unary("ping", None)
    checks["server_result"] = result == "pong"
    checks["server_span"] = spans[-1]["op"] == "rpc.server"
    checks["trace_continued"] = spans[-1]["trace_id"] == spans[-2]["trace_id"]

    def failing(details, request):
        raise RuntimeError("down")

    with contextlib.suppress(RuntimeError):
        client.intercept_unary_unary(failing, Details("/svc/Fail"), "x")
    checks["client_error"] = spans[-1]["status"] == "error"
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
