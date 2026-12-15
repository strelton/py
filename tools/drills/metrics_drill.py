import asyncio
import json
import time

from ingest.simulator import IngestServer

import strelton
from strelton.metrics import (
    CardinalityGuard,
    ExponentialHistogram,
    capture_histogram,
    counter,
    distribution,
    gauge,
    increment,
    set_metric,
    timer,
)

KEY = "bra_test_" + "m" * 24


def main() -> int:
    server = IngestServer().start()
    dsn = f"http://{KEY}@127.0.0.1:{server.port}/demo"
    checks: dict[str, bool] = {}
    try:
        checks["init"] = strelton.init(
            dsn=dsn,
            mode="inline",
            tracing=True,
            traces_sample_rate=1.0,
        )

        counter("requests", 3, unit="count", tags={"route": "/x"})
        gauge("queue_depth", 4, unit="items", tags={"queue": "default"})
        set_metric("tenant", "acme", tags={"tier": "gold"})
        strelton.flush(2.0)
        events = server.requests()
        checks["counter"] = _find(events, "requests", "counter", 3.0, "/x")
        checks["gauge"] = _find(events, "queue_depth", "gauge", 4.0, None)
        checks["set"] = _find(events, "tenant", "set", "acme", None)

        increment(
            "checkout.total value",
            2,
            unit="request/s",
            tags={"http.route": "/x", "bad key!": "v"},
        )
        strelton.flush(2.0)
        normalized = _last_named(server, "checkout.total_value")
        checks["normalized"] = (
            normalized.get("unit") == "requests"
            and normalized.get("tags") == {"http.route": "/x", "badkey": "v"}
        )

        with strelton.start_span("metric-span"):
            distribution(
                "latency",
                12.5,
                unit="ms",
                tags={"route": "/span"},
            )
        strelton.flush(2.0)
        latency = _last_named(server, "latency")
        snapshot = latency.get("value", {})
        exemplars = snapshot.get("exemplars", [])
        checks["distribution"] = (
            latency.get("metric_type") == "distribution"
            and snapshot.get("count") == 1
            and snapshot.get("sum") == 12.5
            and len(exemplars) == 1
            and bool(exemplars[0].get("trace_id"))
            and bool(exemplars[0].get("span_id"))
        )

        distribution("latency-untraced", 1.0)
        strelton.flush(2.0)
        untraced = (
            _last_named(server, "latency-untraced")
            .get("value", {})
            .get("exemplars", [])
        )
        checks["exemplar_untraced"] = (
            len(untraced) == 1
            and "trace_id" not in untraced[0]
            and "span_id" not in untraced[0]
        )

        first = ExponentialHistogram()
        for value in (1.0, 2.0, 3.0):
            first.observe(value)
        second = ExponentialHistogram()
        second.observe(10.0)
        first.merge(second)
        merged = first.snapshot()
        checks["histogram"] = (
            merged["count"] == 4
            and merged["sum"] == 16.0
            and merged["min"] == 1.0
            and merged["max"] == 10.0
            and 1.0 <= first.quantile(0.5) <= 10.0
        )
        capture_histogram(
            "merged",
            first,
            unit="ms",
            tags={"route": "/merged"},
        )
        strelton.flush(2.0)
        checks["histogram_event"] = _last_named(server, "merged").get(
            "value", {}
        ).get("count") == 4

        guard = CardinalityGuard(max_values=2)
        values = [
            guard.apply("metric", {"route": route})["route"]
            for route in ("a", "b", "c", "c")
        ]
        checks["cardinality"] = (
            values[:2] == ["a", "b"]
            and values[2:] == ["__overflow__", "__overflow__"]
            and guard.snapshot()["overflow"]["metric.route"] == 2
        )

        with timer("block", tags={"route": "/block"}):
            time.sleep(0.005)
        strelton.flush(2.0)
        block = _last_named(server, "block")
        checks["timer_block"] = (
            block.get("metric_type") == "distribution"
            and block.get("value", {}).get("count") == 1
            and block.get("unit") == "ms"
        )

        @timer("decorated")
        def decorated(value: int) -> int:
            return value + 1

        checks["decorated_value"] = decorated(1) == 2
        strelton.flush(2.0)
        checks["timer_decorator"] = _last_named(
            server, "decorated"
        ).get("value", {}).get("count") == 1

        @timer("async")
        async def async_timer() -> int:
            await asyncio.sleep(0.001)
            return 3

        checks["async_value"] = asyncio.run(async_timer()) == 3
        strelton.flush(2.0)
        checks["timer_async"] = _last_named(
            server, "async"
        ).get("value", {}).get("count") == 1
    finally:
        strelton.close()
        server.stop()
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _find(
    requests: list[dict[str, object]],
    name: str,
    metric_type: str,
    value: object,
    route: object,
) -> bool:
    for request in requests:
        payload = request.get("payload", {})
        if not isinstance(payload, dict):
            continue
        if payload.get("name") != name:
            continue
        if payload.get("metric_type") != metric_type:
            continue
        if payload.get("value") != value:
            continue
        if route is not None and payload.get("tags", {}).get("route") != route:
            continue
        return True
    return False


def _last_named(server: IngestServer, name: str) -> dict[str, object]:
    for request in reversed(server.requests()):
        payload = request.get("payload", {})
        if isinstance(payload, dict) and payload.get("name") == name:
            return payload
    return {}


if __name__ == "__main__":
    raise SystemExit(main())
