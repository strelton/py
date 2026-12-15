import contextlib
import json
from types import SimpleNamespace
from typing import Any

from strelton.celery_integration import (
    CeleryInstrumentation,
    instrument_celery,
    instrument_celery_task,
)
from strelton.tracing import configure_tracing, set_span_sink, start_span


def main() -> int:
    checks: dict[str, bool] = {}
    events: list[dict[str, Any]] = []
    spans: list[dict[str, Any]] = []
    configure_tracing(True, 1.0)
    set_span_sink(spans.append)
    trace_id = "a" * 32
    parent_id = "b" * 16
    traceparent = f"00-{trace_id}-{parent_id}-01"

    try:
        from celery import Celery
    except ImportError:
        checks["celery_import"] = False
    else:
        app = Celery("strelton-drill", broker="memory://", backend="cache+memory://")
        app.conf.update(
            task_always_eager=True,
            task_eager_propagates=True,
            task_store_eager_result=False,
        )

        @app.task(name="drill.add")
        def add(left: int, right: int) -> int:
            return left + right

        @app.task(name="drill.fail")
        def fail() -> None:
            raise RuntimeError("task boom")

        instrumentation = instrument_celery(app, handler=events.append, tracing=True)
        result = add.apply_async((2, 3), headers={"traceparent": traceparent})
        checks["eager_result"] = result.get() == 5
        checks["same_instrumentation"] = (
            instrument_celery(app, handler=events.append) is instrumentation
        )
        success = next(
            (event for event in events if event["task_name"] == "drill.add"),
            None,
        )
        checks["success_event"] = (
            success is not None
            and success["status"] == "ok"
            and success["task_id"]
            and success["duration_ms"] >= 0
        )
        checks["trace_continuation"] = (
            success is not None
            and success.get("trace_id") == trace_id
            and success.get("parent_span_id") == parent_id
            and any(span["trace_id"] == trace_id for span in spans)
        )
        with contextlib.suppress(RuntimeError):
            fail.apply_async(headers={"traceparent": traceparent})
        failure = next(
            (event for event in events if event["task_name"] == "drill.fail"),
            None,
        )
        checks["failure_event"] = (
            failure is not None
            and failure["status"] == "error"
            and failure.get("error_type") == "RuntimeError"
        )

    task = SimpleNamespace(
        name="drill.wrapped",
        request=SimpleNamespace(
            id="task-1",
            retries=2,
            headers={"traceparent": traceparent},
            delivery_info={"routing_key": "drill"},
        ),
        run=lambda value: value * 2,
    )
    wrapped_events: list[dict[str, Any]] = []
    instrument_celery_task(task, handler=wrapped_events.append, tracing=True)
    checks["wrapped_result"] = task.run(4) == 8
    checks["wrapped_event"] = (
        len(wrapped_events) == 1
        and wrapped_events[0]["task_name"] == "drill.wrapped"
        and wrapped_events[0]["retries"] == 2
        and wrapped_events[0]["trace_id"] == trace_id
    )

    outbound: list[dict[str, Any]] = []

    def apply_async(**kwargs: Any) -> None:
        outbound.append(kwargs)

    producer_task = SimpleNamespace(
        name="drill.producer",
        request=SimpleNamespace(id="task-2", retries=0, headers={}),
        run=lambda: None,
        apply_async=apply_async,
    )
    instrument_celery_task(producer_task, tracing=True)
    with start_span("producer") as span:
        span.baggage["custom"] = "1"
        producer_task.apply_async(
            headers={"x-user": "kept", "baggage": "vendor=value"}
        )
    propagated = outbound[-1]["headers"]
    checks["propagation"] = (
        propagated.get("traceparent", "").startswith(
            f"00-{span.trace_id}-{span.span_id}-"
        )
        and propagated.get("x-user") == "kept"
        and "vendor=value" in propagated.get("baggage", "")
        and "custom=1" in propagated.get("baggage", "")
    )

    direct = CeleryInstrumentation(handler=wrapped_events.append, tracing=False)
    direct.before(task, "direct-1")
    direct.after(task, "direct-1", state_name="success")
    checks["direct"] = wrapped_events[-1]["task_id"] == "direct-1"

    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
