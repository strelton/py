from __future__ import annotations

import sys
import threading
from types import TracebackType
from typing import Any, Callable, Optional, TextIO

from strelton.core.redaction import redact


class PrintCapture:
    def __init__(
        self,
        *,
        enabled: bool = False,
        max_lines: int = 1000,
        max_chars: int = 64 * 1024,
        echo: bool = True,
        redact_text: bool = True,
        handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    ) -> None:
        self.enabled = bool(enabled)
        self.max_lines = max(1, int(max_lines))
        self.max_chars = max(1, int(max_chars))
        self.echo = bool(echo)
        self.redact_text = bool(redact_text)
        self.handler = handler
        self._saved: tuple[TextIO, TextIO] | None = None
        self._lock = threading.Lock()
        self._lines: dict[str, list[str]] = {"stdout": [], "stderr": []}
        self._partial: dict[str, str] = {"stdout": "", "stderr": ""}
        self._chars = 0
        self._dropped = 0
        self._truncated = False

    def __enter__(self) -> PrintCapture:
        if not self.enabled:
            return self
        self._saved = (sys.stdout, sys.stderr)
        sys.stdout = _Tee("stdout", self, self._saved[0])
        sys.stderr = _Tee("stderr", self, self._saved[1])
        return self

    def __exit__(
        self,
        exc_type: Optional[type[BaseException]],
        exc: Optional[BaseException],
        traceback: Optional[TracebackType],
    ) -> None:
        if self._saved is None:
            return
        self._flush_partial()
        sys.stdout, sys.stderr = self._saved
        self._saved = None
        self._emit()

    def write(self, stream: str, text: str) -> None:
        if not text:
            return
        with self._lock:
            for char in text:
                if self._chars >= self.max_chars:
                    self._truncated = True
                    break
                self._chars += 1
                if char == "\n":
                    self._append_line(stream, self._partial[stream])
                    self._partial[stream] = ""
                else:
                    self._partial[stream] += char

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            lines = {name: list(values) for name, values in self._lines.items()}
        return {
            "lines": lines,
            "dropped": self._dropped,
            "truncated": self._truncated,
        }

    def _append_line(self, stream: str, text: str) -> None:
        lines = self._lines[stream]
        if len(lines) >= self.max_lines:
            self._dropped += 1
            return
        value = redact(text) if self.redact_text else text
        lines.append(str(value)[: self.max_chars])

    def _flush_partial(self) -> None:
        with self._lock:
            for stream, text in self._partial.items():
                if text:
                    self._append_line(stream, text)
                    self._partial[stream] = ""

    def _emit(self) -> None:
        if self.handler is None:
            return
        snapshot = self.snapshot()
        for stream, lines in snapshot["lines"].items():
            for line in lines:
                self.handler(
                    {
                        "type": "log",
                        "source": stream,
                        "message": line,
                        "truncated": snapshot["truncated"],
                    }
                )
        if snapshot["dropped"]:
            self.handler(
                {
                    "type": "log",
                    "source": "print",
                    "message": "print capture dropped lines",
                    "dropped": snapshot["dropped"],
                }
            )


class _Tee:
    def __init__(self, name: str, capture: PrintCapture, original: TextIO) -> None:
        self.name = name
        self.capture = capture
        self.original = original

    def write(self, text: str) -> int:
        self.capture.write(self.name, str(text))
        if self.capture.echo:
            self.original.write(text)
        return len(text)

    def flush(self) -> None:
        if self.capture.echo:
            self.original.flush()

    def __getattr__(self, name: str) -> Any:
        return getattr(self.original, name)


def capture_print(**kwargs: Any) -> PrintCapture:
    return PrintCapture(**kwargs)


__all__ = ["PrintCapture", "capture_print"]
