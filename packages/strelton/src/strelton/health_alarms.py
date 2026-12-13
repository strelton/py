import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Callable, Optional


@dataclass(frozen=True)
class AlarmRule:
    name: str
    metric: str
    threshold: float
    comparison: str = "above"
    cooldown_seconds: float = 60.0

    def __post_init__(self) -> None:
        if not self.name or not self.metric:
            raise ValueError("alarm name and metric are required")
        if self.comparison not in {"above", "below"}:
            raise ValueError("comparison must be above or below")
        if self.cooldown_seconds < 0:
            raise ValueError("cooldown must not be negative")

    def triggered(self, value: float) -> bool:
        if self.comparison == "above":
            return value > self.threshold
        return value < self.threshold


class HealthAlarms:
    def __init__(
        self,
        rules: list[AlarmRule],
        *,
        handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    ) -> None:
        self.rules = tuple(rules)
        self.handler = handler
        self._last: dict[str, float] = {}

    def check(
        self,
        values: Mapping[str, float],
        *,
        now: Optional[float] = None,
    ) -> list[dict[str, Any]]:
        current = time.monotonic() if now is None else now
        fired: list[dict[str, Any]] = []
        for rule in self.rules:
            value = values.get(rule.metric)
            if value is None or not rule.triggered(float(value)):
                continue
            previous = self._last.get(rule.name)
            if previous is not None and current - previous < rule.cooldown_seconds:
                continue
            self._last[rule.name] = current
            event = {
                "type": "health_alarm",
                "name": rule.name,
                "metric": rule.metric,
                "value": float(value),
                "threshold": rule.threshold,
                "comparison": rule.comparison,
            }
            fired.append(event)
            if self.handler is not None:
                self.handler(event)
        return fired


__all__ = ["AlarmRule", "HealthAlarms"]
