from __future__ import annotations

import atexit
import json
import queue
import random
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, Optional

from strelton import __version__

from .tracing import _suppress_http_requests


class Priority(IntEnum):
    CRITICAL = 0
    ERROR = 1
    TRANSACTION = 2
    DEFAULT = 3


@dataclass
class TransportConfig:
    endpoint: str
    mode: str = "thread"
    max_queue: int = 1000
    timeout: float = 2.0
    max_retries: int = 3
    base_backoff: float = 0.05
    max_backoff: float = 1.0
    breaker_threshold: int = 5
    breaker_reset: float = 5.0
    headers: dict[str, str] = field(default_factory=dict)
    wire_version: str = "auto"

    def __post_init__(self) -> None:
        if self.mode not in {"inline", "thread", "at_exit", "dry_run"}:
            raise ValueError(f"unknown transport mode: {self.mode}")
        if self.max_queue < 1:
            raise ValueError("max_queue must be at least 1")
        if self.wire_version not in {"auto", "1", "2"}:
            raise ValueError("wire_version must be auto, 1 or 2")


class Transport:
    def __init__(self, config: TransportConfig) -> None:
        self._config = config
        self._queue: queue.PriorityQueue[tuple[int, int, dict[str, Any]]] = (
            queue.PriorityQueue(maxsize=config.max_queue)
        )
        self._lock = threading.Lock()
        self._sequence = 0
        self._sent = 0
        self._failed = 0
        self._dropped = 0
        self._purged = 0
        self._retries = 0
        self._failures = 0
        self._wire_version = 1 if config.wire_version == "auto" else int(config.wire_version)
        self._open_until = 0.0
        self._rate_limited_until = 0.0
        self._rate_limit_reason = ""
        self._rate_limited = 0
        self._idle = threading.Event()
        self._idle.set()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._at_exit: list[dict[str, Any]] = []
        if config.mode == "thread":
            self._thread = threading.Thread(
                target=self._worker,
                name="strelton-transport",
                daemon=True,
            )
            self._thread.start()
        elif config.mode == "at_exit":
            atexit.register(self.flush)

    def send(
        self,
        event: dict[str, Any],
        priority: Priority = Priority.DEFAULT,
    ) -> bool:
        if self._config.mode == "inline":
            return self._deliver(event)
        if self._config.mode == "at_exit":
            with self._lock:
                self._at_exit.append(event)
            return True
        if self._config.mode == "dry_run":
            with self._lock:
                self._sent += 1
            return True
        if self._rate_limit_active():
            with self._lock:
                self._rate_limited += 1
            return False
        with self._lock:
            self._sequence += 1
            item = (int(priority), self._sequence, event)
        try:
            self._queue.put_nowait(item)
        except queue.Full:
            with self._lock:
                self._dropped += 1
            return False
        self._idle.clear()
        return True

    def flush(self, timeout: Optional[float] = None) -> bool:
        if self._config.mode in {"inline", "dry_run"}:
            return True
        if self._config.mode == "at_exit":
            with self._lock:
                pending = list(self._at_exit)
                self._at_exit.clear()
            ok = True
            for event in pending:
                ok = self._deliver(event) and ok
            return ok
        return self._idle.wait(timeout)

    def close(self, timeout: Optional[float] = None) -> None:
        if self._config.mode == "thread":
            self.flush(timeout)
            self._stop.set()
            self._queue.put((int(Priority.CRITICAL), 0, {"__stop__": True}))
            if self._thread is not None:
                self._thread.join(timeout)
        elif self._config.mode == "at_exit":
            self.flush(timeout)

    def stats(self) -> dict[str, Any]:
        with self._lock:
            return {
                "sent": self._sent,
                "failed": self._failed,
                "dropped": self._dropped,
                "purged": self._purged,
                "retries": self._retries,
                "queued": self._queue.qsize(),
                "wire_version": self._wire_version,
                "rate_limited": self._rate_limited,
                "rate_limited_for": max(
                    0.0, round(self._rate_limited_until - time.monotonic(), 3)
                ),
                "rate_limit_reason": self._rate_limit_reason,
            }

    def purge(self) -> int:
        purged = 0
        while True:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break
            else:
                self._queue.task_done()
                purged += 1
        with self._lock:
            purged += len(self._at_exit)
            self._at_exit.clear()
            self._purged += purged
            if self._queue.empty():
                self._idle.set()
        return purged

    def _worker(self) -> None:
        while not self._stop.is_set():
            try:
                _, _, event = self._queue.get(timeout=0.1)
            except queue.Empty:
                if self._queue.empty():
                    self._idle.set()
                continue
            try:
                if event.get("__stop__"):
                    return
                self._deliver(event)
            finally:
                self._queue.task_done()
                if self._queue.empty():
                    self._idle.set()

    def _deliver(self, event: dict[str, Any]) -> bool:
        if self._rate_limit_active():
            with self._lock:
                self._rate_limited += 1
            return False
        if self._breaker_open():
            with self._lock:
                self._failed += 1
            return False
        ok = self._send_with_retry(event)
        with self._lock:
            if ok:
                self._sent += 1
                self._failures = 0
            else:
                self._failed += 1
                self._failures += 1
                if self._failures >= self._config.breaker_threshold:
                    self._open_until = time.monotonic() + self._config.breaker_reset
        return ok

    def _breaker_open(self) -> bool:
        with self._lock:
            return self._open_until > time.monotonic()

    def _rate_limit_active(self) -> bool:
        with self._lock:
            return self._rate_limited_until > time.monotonic()

    def _apply_rate_limit(self, seconds: float, reason: str) -> None:
        if seconds <= 0:
            return
        with self._lock:
            until = time.monotonic() + seconds
            if until > self._rate_limited_until:
                self._rate_limited_until = until
                self._rate_limit_reason = reason

    def _send_with_retry(self, event: dict[str, Any]) -> bool:
        attempts = max(0, self._config.max_retries) + 1
        for attempt in range(attempts):
            ok, retry_after = self._post(event)
            if ok:
                return True
            if attempt + 1 >= attempts:
                return False
            delay = min(
                self._config.max_backoff,
                self._config.base_backoff * (2**attempt),
            )
            delay *= 0.5 + random.random()
            if retry_after is not None:
                delay = min(delay, retry_after)
            time.sleep(delay)
            with self._lock:
                self._retries += 1
        return False

    def _post(self, event: dict[str, Any]) -> tuple[bool, Optional[float]]:
        try:
            payload = json.dumps(event, separators=(",", ":")).encode("utf-8")
        except Exception:
            return False, None
        headers = {
            "Content-Type": "application/json",
            "User-Agent": f"strelton-python/{__version__}",
            "X-Strelton-Wire": str(self._wire_version),
            "X-Strelton-Wire-Supported": "1,2",
        }
        headers.update(self._config.headers)
        request = urllib.request.Request(
            self._config.endpoint,
            data=payload,
            headers=headers,
            method="POST",
        )
        try:
            with _suppress_http_requests(), urllib.request.urlopen(
                request,
                timeout=self._config.timeout,
            ) as response:
                self._negotiate_wire(response.headers.get("X-Strelton-Wire"))
                return 200 <= response.status < 300, None
        except urllib.error.HTTPError as exc:
            retry_after = _retry_after(exc.headers.get("Retry-After"))
            header = exc.headers.get("X-Sentry-Rate-Limits") or exc.headers.get(
                "X-Strelton-Rate-Limits"
            )
            header_seconds = _rate_limit_seconds(header)
            if exc.code == 429 or header_seconds is not None:
                seconds = max(retry_after or 0.0, header_seconds or 0.0)
                self._apply_rate_limit(seconds or 60.0, f"http_{exc.code}")
            return False, retry_after
        except Exception:
            return False, None

    def _negotiate_wire(self, value: Optional[str]) -> None:
        if value not in {"1", "2"}:
            return
        version = int(value)
        if self._config.wire_version == "1":
            return
        if self._config.wire_version == "2" and version != 1:
            return
        self._wire_version = version


def _rate_limit_seconds(value: Optional[str]) -> Optional[float]:
    if not value:
        return None
    windows = []
    for part in value.split(","):
        candidate = part.strip().split(":", 1)[0].strip()
        try:
            windows.append(float(candidate))
        except ValueError:
            continue
    if not windows:
        return None
    return max(0.0, min(max(windows), 3600.0))


def _retry_after(value: Optional[str]) -> Optional[float]:
    if value is None:
        return None
    try:
        seconds = float(value)
    except ValueError:
        return None
    return max(0.0, min(seconds, 5.0))


__all__ = ["Priority", "Transport", "TransportConfig"]
