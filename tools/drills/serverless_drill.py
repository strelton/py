import asyncio
import contextlib
import json
import os
from types import SimpleNamespace

from ingest.simulator import IngestServer

import strelton
from strelton.serverless import flush_lambda, is_lambda

KEY = "bra_test_" + "l" * 24


def main() -> int:
    saved = os.environ.get("AWS_LAMBDA_FUNCTION_NAME")
    os.environ["AWS_LAMBDA_FUNCTION_NAME"] = "demo-fn"
    server = IngestServer().start()
    dsn = f"http://{KEY}@127.0.0.1:{server.port}/demo"
    checks: dict[str, bool] = {}
    try:
        checks["is_lambda"] = is_lambda(
            {"AWS_LAMBDA_FUNCTION_NAME": "fn"}
        ) and not is_lambda({})
        checks["init"] = strelton.init(dsn=dsn, mode="inline")

        @strelton.lambda_handler
        def handler(event: dict[str, int], context: object) -> int:
            return event["value"] + 1

        context = SimpleNamespace(
            function_name="demo-fn",
            function_version="7",
            invoked_function_arn="arn:aws:lambda:region:acct:function:demo-fn",
            request_id="request-1",
            memory_limit_in_mb=128,
        )
        checks["result"] = handler({"value": 41}, context) == 42
        cold = _cold_events(server)
        checks["cold_start"] = len(cold) == 1
        checks["cold_fields"] = (
            cold[0].get("check_in_id") == "demo-fn"
            and cold[0].get("request_id") == "request-1"
            and cold[0].get("function_name") == "demo-fn"
            and cold[0].get("memory_limit_in_mb") == "128"
            and isinstance(cold[0].get("module_ms"), (int, float))
            and cold[0].get("module_ms") >= 0
        )
        handler({"value": 1}, context)
        checks["cold_once"] = len(_cold_events(server)) == 1

        @strelton.lambda_handler
        def failing(event: dict[str, int], context: object) -> int:
            raise RuntimeError("lambda boom")

        with contextlib.suppress(RuntimeError):
            failing({"value": 1}, context)
        checks["crash"] = any(
            request["payload"].get("type") == "RuntimeError"
            for request in server.requests()
        )

        @strelton.lambda_handler
        async def async_handler(event: dict[str, int], context: object) -> int:
            return event["value"] + 1

        checks["async"] = asyncio.run(
            async_handler({"value": 6}, context)
        ) == 7
        checks["flush"] = flush_lambda(1.0) is True
    finally:
        strelton.close()
        server.stop()
        if saved is None:
            os.environ.pop("AWS_LAMBDA_FUNCTION_NAME", None)
        else:
            os.environ["AWS_LAMBDA_FUNCTION_NAME"] = saved
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _cold_events(server: IngestServer) -> list[dict[str, object]]:
    return [
        request["payload"]
        for request in server.requests()
        if request["payload"].get("type") == "lambda_cold_start"
    ]


if __name__ == "__main__":
    raise SystemExit(main())
