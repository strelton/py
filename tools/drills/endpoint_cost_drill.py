import json

from strelton.observability.accounting import RequestAccount
from strelton.observability.endpoint_cost import (
    EndpointCostError,
    EndpointCostTable,
    calculate_endpoint_cost,
    endpoint_cost_event,
    normalise_endpoint,
)


def main() -> int:
    direct = calculate_endpoint_cost(
        "/checkout",
        cpu_ms=3_600_000,
        requests=1,
        price_per_cpu_hour=0.10,
        currency="USD",
    )
    table = EndpointCostTable(price_per_cpu_hour=0.10, max_endpoints=2)
    table.add("/users/123", cpu_ms=1_800_000, requests=2)
    table.add("/users/456", cpu_ms=900_000, requests=1)
    table.add("/health?token=secret", cpu_ms=900_000, requests=1)
    table.add("/orders/999", cpu_ms=1_800_000, requests=2)
    events: list[dict] = []
    event = endpoint_cost_event(table, handler=events.append)
    recorded = EndpointCostTable(price_per_cpu_hour=0.10)
    recorded.record(
        "/api/items",
        RequestAccount(cpu_ms=1_200_000, wall_ms=0, allocated_bytes=0, peak_bytes=0),
    )
    invalid = 0
    for call in (
        lambda: EndpointCostTable(price_per_cpu_hour=-1),
        lambda: table.add("/bad", cpu_ms=-1),
        lambda: table.add("/bad", cpu_ms=1, requests=1.5),
        lambda: normalise_endpoint(1),
    ):
        try:
            call()
        except EndpointCostError:
            invalid += 1
    summary = table.summary()
    checks = {
        "direct": direct.cpu_hours == 1.0
        and direct.cost == 0.1
        and direct.cost_per_1k_requests == 100.0,
        "normalise": normalise_endpoint("/users/123")
        == "/users/:id"
        and normalise_endpoint("/users/550e8400-e29b-41d4-a716-446655440000")
        == "/users/:uuid"
        and normalise_endpoint("/blob/0123456789abcdef0123")
        == "/blob/:hash"
        and normalise_endpoint("/health?token=secret") == "/health",
        "merge": summary["requests"] == 6
        and summary["cpu_ms"] == 5_400_000
        and summary["cpu_hours"] == 1.5
        and summary["cost"] == 0.15
        and summary["cost_per_1k_requests"] == 25.0,
        "bounded": len(summary["endpoints"]) == 2
        and summary["collapsed"] == 1
        and any(item["endpoint"] == "other" for item in summary["endpoints"]),
        "sorted": [item["endpoint"] for item in summary["endpoints"]]
        == ["/users/:id", "other"],
        "assumptions": summary["assumptions"]["requests_per_unit"] == 1000
        and summary["assumptions"]["cpu_ms_per_hour"] == 3_600_000.0,
        "event": event["type"] == "endpoint_cost"
        and event["cost"] == 0.15
        and events[0]["requests"] == 6
        and "token" not in json.dumps(event),
        "record": recorded.total().requests == 1
        and recorded.total().cpu_hours == 0.333333333,
        "invalid": invalid == 4,
    }
    table.reset()
    checks["reset"] = table.total().requests == 0 and table.snapshot() == []
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
