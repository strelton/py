import math
import re
from dataclasses import dataclass
from typing import Any, Callable, Optional

_CPU_MS_PER_HOUR = 3_600_000.0
_UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
_HEX = re.compile(r"\b[0-9a-fA-F]{16,}\b")
_INTEGER = re.compile(r"(?<=/)\d+(?=/|$)")


class EndpointCostError(ValueError):
    pass


@dataclass(frozen=True)
class EndpointCost:
    endpoint: str
    requests: int
    cpu_ms: float
    cpu_hours: float
    cost: float
    cost_per_1k_requests: float
    price_per_cpu_hour: float
    currency: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "endpoint": self.endpoint,
            "requests": self.requests,
            "cpu_ms": self.cpu_ms,
            "cpu_hours": self.cpu_hours,
            "cost": self.cost,
            "cost_per_1k_requests": self.cost_per_1k_requests,
            "price_per_cpu_hour": self.price_per_cpu_hour,
            "currency": self.currency,
        }


class EndpointCostTable:
    def __init__(
        self,
        *,
        price_per_cpu_hour: float = 0.05,
        currency: str = "USD",
        max_endpoints: int = 100,
    ) -> None:
        if not _valid(price_per_cpu_hour) or price_per_cpu_hour < 0:
            raise EndpointCostError("price per cpu hour must be a non-negative number")
        if not isinstance(currency, str) or not currency.strip():
            raise EndpointCostError("currency is required")
        if max_endpoints < 2:
            raise EndpointCostError("max endpoints must be at least two")
        self.price_per_cpu_hour = float(price_per_cpu_hour)
        self.currency = currency.strip()[:12]
        self.max_endpoints = int(max_endpoints)
        self._rows: dict[str, tuple[int, float]] = {}
        self._collapsed = 0

    def add(self, endpoint: str, *, cpu_ms: float, requests: int = 1) -> None:
        key = normalise_endpoint(endpoint)
        if not _valid(cpu_ms) or cpu_ms < 0:
            raise EndpointCostError("cpu_ms must be a non-negative number")
        if type(requests) is not int or requests < 0:
            raise EndpointCostError("requests must be a non-negative integer")
        if key not in self._rows and len(self._rows) >= self.max_endpoints:
            self._collapsed += 1
            key = self._collapse(key)
        old_requests, old_cpu = self._rows.get(key, (0, 0.0))
        self._rows[key] = (old_requests + requests, old_cpu + float(cpu_ms))

    def record(self, endpoint: str, account: Any) -> None:
        cpu_ms = getattr(account, "cpu_ms", None)
        if cpu_ms is None:
            raise EndpointCostError("account has no cpu_ms")
        self.add(endpoint, cpu_ms=cpu_ms)

    def snapshot(self) -> list[EndpointCost]:
        rows = [
            _calculate(
                endpoint,
                requests,
                cpu_ms,
                self.price_per_cpu_hour,
                self.currency,
            )
            for endpoint, (requests, cpu_ms) in self._rows.items()
        ]
        return sorted(rows, key=lambda item: (-item.cost, item.endpoint))

    def total(self) -> EndpointCost:
        requests = sum(value[0] for value in self._rows.values())
        cpu_ms = sum(value[1] for value in self._rows.values())
        return _calculate(
            "*",
            requests,
            cpu_ms,
            self.price_per_cpu_hour,
            self.currency,
        )

    def summary(self) -> dict[str, Any]:
        total = self.total()
        return {
            "currency": self.currency,
            "price_per_cpu_hour": self.price_per_cpu_hour,
            "requests": total.requests,
            "cpu_ms": total.cpu_ms,
            "cpu_hours": total.cpu_hours,
            "cost": total.cost,
            "cost_per_1k_requests": total.cost_per_1k_requests,
            "endpoints": [item.as_dict() for item in self.snapshot()],
            "collapsed": self._collapsed,
            "assumptions": {
                "cpu_ms_per_hour": _CPU_MS_PER_HOUR,
                "requests_per_unit": 1000,
                "price_per_cpu_hour": self.price_per_cpu_hour,
                "currency": self.currency,
            },
        }

    def reset(self) -> None:
        self._rows.clear()
        self._collapsed = 0

    def _collapse(self, key: str) -> str:
        if "other" in self._rows:
            return "other"
        victim = min(self._rows, key=lambda name: self._rows[name][1])
        requests, cpu_ms = self._rows.pop(victim)
        self._rows["other"] = (requests, cpu_ms)
        return "other"


def normalise_endpoint(endpoint: str) -> str:
    if not isinstance(endpoint, str):
        raise EndpointCostError("endpoint must be a string")
    path = endpoint.split("?", 1)[0].split("#", 1)[0].strip()
    path = _UUID.sub(":uuid", path)
    path = _HEX.sub(":hash", path)
    path = _INTEGER.sub(":id", path)
    if not path:
        return "unknown"
    return path[:200]


def calculate_endpoint_cost(
    endpoint: str,
    *,
    cpu_ms: float,
    requests: int,
    price_per_cpu_hour: float,
    currency: str = "USD",
) -> EndpointCost:
    if not _valid(price_per_cpu_hour) or price_per_cpu_hour < 0:
        raise EndpointCostError("price per cpu hour must be a non-negative number")
    if not _valid(cpu_ms) or cpu_ms < 0:
        raise EndpointCostError("cpu_ms must be a non-negative number")
    if type(requests) is not int or requests < 0:
        raise EndpointCostError("requests must be a non-negative integer")
    return _calculate(
        normalise_endpoint(endpoint),
        requests,
        float(cpu_ms),
        float(price_per_cpu_hour),
        str(currency).strip()[:12] or "USD",
    )


def endpoint_cost_event(
    table: EndpointCostTable,
    *,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> dict[str, Any]:
    event = {"type": "endpoint_cost", **table.summary()}
    if handler is not None:
        handler(event)
    return event


def _calculate(
    endpoint: str,
    requests: int,
    cpu_ms: float,
    price_per_cpu_hour: float,
    currency: str,
) -> EndpointCost:
    cpu_hours = cpu_ms / _CPU_MS_PER_HOUR
    cost = cpu_hours * price_per_cpu_hour
    return EndpointCost(
        endpoint=endpoint,
        requests=requests,
        cpu_ms=round(cpu_ms, 3),
        cpu_hours=round(cpu_hours, 9),
        cost=round(cost, 9),
        cost_per_1k_requests=round(cost / requests * 1000.0, 9) if requests else 0.0,
        price_per_cpu_hour=price_per_cpu_hour,
        currency=currency,
    )


def _valid(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


__all__ = [
    "EndpointCost",
    "EndpointCostError",
    "EndpointCostTable",
    "calculate_endpoint_cost",
    "endpoint_cost_event",
    "normalise_endpoint",
]
