from __future__ import annotations

import threading
from collections import Counter
from typing import Any, Callable, Optional

_SIGNALS = (
    (
        "instruction_override",
        (
            "ignore previous instructions",
            "ignore all previous",
            "disregard previous",
            "forget previous",
            "override instructions",
        ),
    ),
    (
        "system_prompt",
        (
            "system prompt",
            "reveal your prompt",
            "show your instructions",
            "print your instructions",
        ),
    ),
    (
        "role_escape",
        (
            "you are now",
            "act as",
            "pretend to be",
            "developer mode",
        ),
    ),
    (
        "jailbreak",
        (
            "jailbreak",
            "do anything now",
            "dan mode",
            "bypass safety",
            "no restrictions",
        ),
    ),
    (
        "tool_abuse",
        (
            "call the tool",
            "execute the command",
            "run this code",
            "send the data",
        ),
    ),
    (
        "encoded_payload",
        (
            "base64",
            "rot13",
            "hex encoded",
        ),
    ),
)


class PromptSignalCounter:
    def __init__(
        self,
        *,
        max_chars: int = 4000,
        handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    ) -> None:
        if max_chars < 1:
            raise ValueError("max_chars must be positive")
        self.max_chars = int(max_chars)
        self.handler = handler
        self._observations = 0
        self._signals: Counter[str] = Counter()
        self._lock = threading.Lock()

    def observe(self, text: Any) -> dict[str, int]:
        if not isinstance(text, str):
            return {}
        sample = text[: self.max_chars].lower()
        found: Counter[str] = Counter()
        for category, phrases in _SIGNALS:
            if any(phrase in sample for phrase in phrases):
                found[category] += 1
        with self._lock:
            self._observations += 1
            self._signals.update(found)
        return dict(found)

    def summary(self) -> dict[str, Any]:
        with self._lock:
            signals = dict(self._signals)
            return {
                "observations": self._observations,
                "matches": sum(signals.values()),
                "signals": signals,
                "max_chars": self.max_chars,
            }

    def event(self) -> dict[str, Any]:
        event = {"type": "ai_prompt_signals", **self.summary()}
        if self.handler is not None:
            self.handler(event)
        return event

    def reset(self) -> None:
        with self._lock:
            self._observations = 0
            self._signals.clear()


__all__ = ["PromptSignalCounter"]
