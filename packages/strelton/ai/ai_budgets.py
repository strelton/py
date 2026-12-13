from __future__ import annotations

import threading
import time
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass
from typing import Any, Callable, Optional


@dataclass(frozen=True)
class BudgetStatus:
    key: str
    tokens: int
    cost: float
    token_limit: Optional[int]
    cost_limit: Optional[float]
    exceeded: bool
    alert: bool

    def snapshot(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "tokens": self.tokens,
            "cost": round(self.cost, 6),
            "token_limit": self.token_limit,
            "cost_limit": self.cost_limit,
            "exceeded": self.exceeded,
            "alert": self.alert,
        }


class AIBudgetManager:
    def __init__(
        self,
        *,
        token_limit: Optional[int] = None,
        cost_limit: Optional[float] = None,
        window_seconds: float = 3600.0,
        alert_ratio: float = 0.8,
        handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    ) -> None:
        if token_limit is not None and token_limit < 0:
            raise ValueError("token limit must not be negative")
        if cost_limit is not None and cost_limit < 0:
            raise ValueError("cost limit must not be negative")
        if not 0.0 < alert_ratio <= 1.0:
            raise ValueError("alert ratio must be between zero and one")
        self.token_limit = token_limit
        self.cost_limit = cost_limit
        self.window_seconds = max(1.0, float(window_seconds))
        self.alert_ratio = float(alert_ratio)
        self.handler = handler
        self._usage: dict[str, tuple[float, int, float]] = {}
        self._alerted: set[str] = set()
        self._lock = threading.Lock()

    def record(
        self,
        *,
        tokens: int = 0,
        cost: float = 0.0,
        user_hash: str = "",
        tenant_hash: str = "",
    ) -> BudgetStatus:
        key = _key(user_hash, tenant_hash)
        now = time.monotonic()
        with self._lock:
            started, used_tokens, used_cost = self._usage.get(key, (now, 0, 0.0))
            if now - started >= self.window_seconds:
                started, used_tokens, used_cost = now, 0, 0.0
                self._alerted.discard(key)
            used_tokens += max(0, int(tokens))
            used_cost += max(0.0, float(cost))
            self._usage[key] = (started, used_tokens, used_cost)
            exceeded = bool(
                (self.token_limit is not None and used_tokens > self.token_limit)
                or (self.cost_limit is not None and used_cost > self.cost_limit)
            )
            alert = bool(
                not exceeded
                and (
                    (
                        self.token_limit is not None
                        and used_tokens >= self.token_limit * self.alert_ratio
                    )
                    or (
                        self.cost_limit is not None
                        and used_cost >= self.cost_limit * self.alert_ratio
                    )
                )
            )
            if alert and key not in self._alerted:
                self._alerted.add(key)
                if self.handler is not None:
                    self.handler(
                        {
                            "type": "ai_budget_alert",
                            "key": key,
                            "tokens": used_tokens,
                            "cost": round(used_cost, 6),
                            "token_limit": self.token_limit,
                            "cost_limit": self.cost_limit,
                        }
                    )
        return BudgetStatus(
            key,
            used_tokens,
            used_cost,
            self.token_limit,
            self.cost_limit,
            exceeded,
            alert,
        )

    def snapshot(self) -> list[dict[str, Any]]:
        with self._lock:
            return [
                {
                    "key": key,
                    "tokens": tokens,
                    "cost": round(cost, 6),
                }
                for key, (_, tokens, cost) in self._usage.items()
            ]


class AIStreamTracker:
    def __init__(
        self,
        name: str,
        *,
        handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    ) -> None:
        self.name = str(name)
        self.handler = handler
        self.chunks = 0
        self.first_token_ms: Optional[float] = None
        self.status = "ok"
        self._started = time.perf_counter()
        self._done = False

    def chunk(self) -> None:
        self.chunks += 1
        if self.first_token_ms is None:
            self.first_token_ms = (time.perf_counter() - self._started) * 1000.0

    def abort(self) -> dict[str, Any]:
        self.status = "aborted"
        return self.finish()

    def finish(self) -> dict[str, Any]:
        self._done = True
        event = {
            "type": "ai_stream",
            "name": self.name,
            "chunks": self.chunks,
            "first_token_ms": self.first_token_ms,
            "duration_ms": round((time.perf_counter() - self._started) * 1000.0, 3),
            "status": self.status,
        }
        if self.handler is not None:
            self.handler(event)
        return event


def track_ai_stream(
    iterable: Any,
    *,
    name: str,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> Iterator[Any]:
    tracker = AIStreamTracker(name, handler=handler)
    completed = False
    try:
        for item in iterable:
            tracker.chunk()
            yield item
        completed = True
    except Exception:
        tracker.status = "error"
        raise
    finally:
        if not completed and tracker.status == "ok":
            tracker.status = "aborted"
        tracker.finish()


async def track_ai_async_stream(
    iterable: Any,
    *,
    name: str,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> AsyncIterator[Any]:
    tracker = AIStreamTracker(name, handler=handler)
    completed = False
    try:
        async for item in iterable:
            tracker.chunk()
            yield item
        completed = True
    except Exception:
        tracker.status = "error"
        raise
    finally:
        if not completed and tracker.status == "ok":
            tracker.status = "aborted"
        tracker.finish()


def _key(user_hash: str, tenant_hash: str) -> str:
    if user_hash:
        return f"user:{user_hash}"
    if tenant_hash:
        return f"tenant:{tenant_hash}"
    return "global"


__all__ = [
    "AIBudgetManager",
    "AIStreamTracker",
    "BudgetStatus",
    "track_ai_async_stream",
    "track_ai_stream",
]
