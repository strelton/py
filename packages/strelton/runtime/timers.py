from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Optional

_MAX_SEARCH_DAYS = 366


@dataclass(frozen=True)
class CronSchedule:
    minute: frozenset[int]
    hour: frozenset[int]
    day: frozenset[int]
    month: frozenset[int]
    weekday: frozenset[int]
    expression: str
    _day_restricted: bool = field(default=False, repr=False)
    _weekday_restricted: bool = field(default=False, repr=False)

    def matches(self, moment: datetime) -> bool:
        if moment.minute not in self.minute or moment.hour not in self.hour:
            return False
        if moment.month not in self.month:
            return False
        day_match = moment.day in self.day
        weekday_match = (moment.isoweekday() % 7) in self.weekday
        if self._day_restricted and self._weekday_restricted:
            return day_match or weekday_match
        if self._day_restricted:
            return day_match
        if self._weekday_restricted:
            return weekday_match
        return True

    def next_after(self, moment: datetime) -> Optional[datetime]:
        current = moment.replace(second=0, microsecond=0) + timedelta(minutes=1)
        limit = current + timedelta(days=_MAX_SEARCH_DAYS)
        while current <= limit:
            if self.matches(current):
                return current
            current += timedelta(minutes=1)
        return None


def parse_cron(expression: str) -> CronSchedule:
    fields = str(expression).split()
    if len(fields) != 5:
        raise ValueError("cron expression must have five fields")
    minute = _parse_field(fields[0], 0, 59)
    hour = _parse_field(fields[1], 0, 23)
    day = _parse_field(fields[2], 1, 31)
    month = _parse_field(fields[3], 1, 12)
    weekday = _parse_field(fields[4], 0, 7, sunday=True)
    return CronSchedule(
        minute=frozenset(minute),
        hour=frozenset(hour),
        day=frozenset(day),
        month=frozenset(month),
        weekday=frozenset(weekday),
        expression=str(expression).strip(),
        _day_restricted=fields[2] != "*",
        _weekday_restricted=fields[4] != "*",
    )


def timer_event(
    name: str,
    schedule: str,
    *,
    source: str = "cron",
    last_run: Optional[datetime] = None,
    next_run: Optional[datetime] = None,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> dict[str, Any]:
    event = {
        "type": "timer",
        "name": str(name)[:200],
        "source": str(source)[:40],
        "schedule": str(schedule)[:120],
        "last_run": last_run.isoformat() if last_run is not None else None,
        "next_run": next_run.isoformat() if next_run is not None else None,
    }
    if handler is not None:
        handler(event)
    return event


def _parse_field(
    text: str,
    minimum: int,
    maximum: int,
    *,
    sunday: bool = False,
) -> set[int]:
    values: set[int] = set()
    for part in text.split(","):
        part = part.strip()
        if not part:
            raise ValueError("empty cron field")
        step = 1
        if "/" in part:
            base, _, step_text = part.partition("/")
            step = int(step_text)
            if step <= 0:
                raise ValueError("cron step must be positive")
        else:
            base = part
        if base == "*":
            start, end = minimum, maximum
        elif "-" in base:
            start_text, _, end_text = base.partition("-")
            start, end = int(start_text), int(end_text)
        else:
            start = int(base)
            end = maximum if step > 1 else start
        if start < minimum or end > maximum or start > end:
            raise ValueError("cron field out of range")
        values.update(range(start, end + 1, step))
    if sunday and 7 in values:
        values.discard(7)
        values.add(0)
    return values


__all__ = ["CronSchedule", "parse_cron", "timer_event"]
