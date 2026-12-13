from __future__ import annotations

import math
from collections import Counter, deque
from dataclasses import dataclass
from typing import Any, Callable, Optional


@dataclass(frozen=True)
class Evaluation:
    call_id: str
    label: str
    score: Optional[float] = None
    user_hash: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "call_id": self.call_id,
            "label": self.label,
            "score": self.score,
            "user_hash": self.user_hash,
        }


class EvaluationHooks:
    def __init__(
        self,
        *,
        max_entries: int = 1000,
        handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    ) -> None:
        if max_entries < 1:
            raise ValueError("max_entries must be positive")
        self.max_entries = int(max_entries)
        self.handler = handler
        self._entries: deque[Evaluation] = deque(maxlen=self.max_entries)

    def record(
        self,
        call_id: str,
        label: str,
        *,
        score: Optional[float] = None,
        user_hash: str = "",
    ) -> Evaluation:
        if not isinstance(call_id, str) or not call_id.strip():
            raise ValueError("call_id is required")
        if not isinstance(label, str) or not label.strip():
            raise ValueError("label is required")
        if score is not None:
            if isinstance(score, bool) or not math.isfinite(float(score)):
                raise ValueError("score must be finite")
            score = float(score)
            if score < 0.0 or score > 1.0:
                raise ValueError("score must be between zero and one")
        entry = Evaluation(
            call_id=call_id.strip()[:200],
            label=label.strip()[:64],
            score=score,
            user_hash=str(user_hash or "")[:128],
        )
        self._entries.append(entry)
        if self.handler is not None:
            self.handler({"type": "ai_evaluation", **entry.as_dict()})
        return entry

    def summary(self) -> dict[str, Any]:
        labels = Counter(entry.label for entry in self._entries)
        scores = [entry.score for entry in self._entries if entry.score is not None]
        return {
            "total": len(self._entries),
            "labels": dict(labels),
            "average_score": round(sum(scores) / len(scores), 6) if scores else None,
            "linked_calls": len({entry.call_id for entry in self._entries}),
            "max_entries": self.max_entries,
        }

    def event(self) -> dict[str, Any]:
        event = {"type": "ai_evaluations", **self.summary()}
        if self.handler is not None:
            self.handler(event)
        return event

    def entries(self) -> tuple[Evaluation, ...]:
        return tuple(self._entries)

    def reset(self) -> None:
        self._entries.clear()


__all__ = ["Evaluation", "EvaluationHooks"]
