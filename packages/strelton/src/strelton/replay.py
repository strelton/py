import time
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Callable, Optional


@dataclass(frozen=True)
class ReplayRecord:
    sequence: int
    timestamp: float
    event: dict[str, Any]


class EventReplay:
    def __init__(self, events: Iterable[dict[str, Any]], *, max_events: int = 10000) -> None:
        self.max_events = max(1, int(max_events))
        records: list[ReplayRecord] = []
        for sequence, event in enumerate(events):
            if sequence >= self.max_events:
                break
            timestamp = float(event.get("timestamp", sequence))
            records.append(ReplayRecord(sequence, timestamp, dict(event)))
        self._records = tuple(sorted(records, key=lambda item: (item.timestamp, item.sequence)))

    def records(self) -> tuple[ReplayRecord, ...]:
        return self._records

    def run(
        self,
        handler: Callable[[dict[str, Any]], Any],
        *,
        speed: float = 0.0,
        sleeper: Callable[[float], Any] = time.sleep,
    ) -> int:
        if speed < 0:
            raise ValueError("speed must not be negative")
        delivered = 0
        previous: Optional[float] = None
        for record in self._records:
            if previous is not None and speed > 0:
                delay = max(0.0, (record.timestamp - previous) / speed)
                if delay:
                    sleeper(delay)
            handler(dict(record.event))
            delivered += 1
            previous = record.timestamp
        return delivered


__all__ = ["EventReplay", "ReplayRecord"]
