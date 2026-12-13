from __future__ import annotations

import math
from collections import Counter, deque
from dataclasses import dataclass
from typing import Any, Callable, Optional

_STATUSES = frozenset({"ok", "error", "rate_limited", "timeout"})


@dataclass(frozen=True)
class ModelAttempt:
    provider: str
    model: str
    status: str
    attempt: int
    duration_ms: float
    retry_after_s: Optional[float] = None
    error_type: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "model": self.model,
            "status": self.status,
            "attempt": self.attempt,
            "duration_ms": self.duration_ms,
            "retry_after_s": self.retry_after_s,
            "error_type": self.error_type,
        }


class ModelResilience:
    def __init__(
        self,
        *,
        max_attempts: int = 1000,
        handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    ) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be positive")
        self.max_attempts = int(max_attempts)
        self.handler = handler
        self._attempts: deque[ModelAttempt] = deque(maxlen=self.max_attempts)
        self._fallbacks: Counter[str] = Counter()

    def record(
        self,
        provider: str,
        model: str,
        *,
        status: str = "ok",
        attempt: int = 1,
        duration_ms: float = 0.0,
        retry_after_s: Optional[float] = None,
        error_type: str = "",
    ) -> ModelAttempt:
        if status not in _STATUSES:
            raise ValueError("unsupported attempt status")
        if type(attempt) is not int or attempt < 1:
            raise ValueError("attempt must be a positive integer")
        if not _finite(duration_ms) or duration_ms < 0:
            raise ValueError("duration_ms must be non-negative")
        if retry_after_s is not None and (
            not _finite(retry_after_s) or retry_after_s < 0
        ):
            raise ValueError("retry_after_s must be non-negative")
        entry = ModelAttempt(
            provider=str(provider or "unknown")[:64],
            model=str(model or "unknown")[:128],
            status=status,
            attempt=attempt,
            duration_ms=round(float(duration_ms), 3),
            retry_after_s=round(float(retry_after_s), 3) if retry_after_s is not None else None,
            error_type=str(error_type or "")[:64],
        )
        self._attempts.append(entry)
        if self.handler is not None:
            self.handler({"type": "ai_model_attempt", **entry.as_dict()})
        return entry

    def fallback(self, from_model: str, to_model: str, *, reason: str = "") -> None:
        key = f"{str(from_model)[:64]}->{str(to_model)[:64]}"
        self._fallbacks[key] += 1
        if self.handler is not None:
            self.handler(
                {
                    "type": "ai_model_fallback",
                    "from_model": str(from_model)[:64],
                    "to_model": str(to_model)[:64],
                    "reason": str(reason)[:64],
                }
            )

    def summary(self) -> dict[str, Any]:
        statuses = Counter(entry.status for entry in self._attempts)
        models = Counter(entry.model for entry in self._attempts)
        durations = [entry.duration_ms for entry in self._attempts]
        retry_after = [
            entry.retry_after_s
            for entry in self._attempts
            if entry.retry_after_s is not None
        ]
        return {
            "attempts": len(self._attempts),
            "retries": sum(1 for entry in self._attempts if entry.attempt > 1),
            "statuses": dict(statuses),
            "rate_limited": statuses.get("rate_limited", 0),
            "errors": statuses.get("error", 0),
            "timeouts": statuses.get("timeout", 0),
            "fallbacks": sum(self._fallbacks.values()),
            "fallback_paths": dict(self._fallbacks),
            "models": dict(models),
            "average_duration_ms": round(sum(durations) / len(durations), 3)
            if durations
            else 0.0,
            "max_retry_after_s": max(retry_after) if retry_after else None,
            "max_attempts": self.max_attempts,
        }

    def event(self) -> dict[str, Any]:
        event = {"type": "ai_model_resilience", **self.summary()}
        if self.handler is not None:
            self.handler(event)
        return event

    def reset(self) -> None:
        self._attempts.clear()
        self._fallbacks.clear()


def _finite(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


__all__ = ["ModelAttempt", "ModelResilience"]
