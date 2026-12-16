from __future__ import annotations

import atexit
import base64
import contextlib
import gzip
import itertools
import json
import logging
import queue
import random
import threading
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import IntEnum
from typing import Any, Optional

from strelton import __version__

from .diskqueue import DiskQueue, QueueItem
from .tracing import _suppress_http_requests

_LOGGER = logging.getLogger("strelton.transport")
_ENVELOPE_FALLBACK = frozenset({400, 404, 405, 413, 415, 422})
_ENVELOPE_TYPE = "application/x-sentry-envelope"


class Priority(IntEnum):
    CRITICAL = 0
    ERROR = 1
    TRANSACTION = 2
    DEFAULT = 3


@dataclass
class TransportConfig:
    endpoint: str
    mode: str = "thread"
    max_queue: int = 10000
    timeout: float = 2.0
    max_retries: int = 3
    base_backoff: float = 0.05
    max_backoff: float = 1.0
    breaker_threshold: int = 5
    breaker_reset: float = 5.0
    headers: dict[str, str] = field(default_factory=dict)
    wire_version: str = "auto"
    workers: int = 4
    batch_size: int = 10
    batch_bytes: int = 512 * 1024
    compress: bool = True
    wire_format: str = "auto"
    spool_dir: str = ""
    spool_max_events: int = 100000
    spool_max_bytes: int = 100 * 1024 * 1024
    spool_fsync: bool = False
    client_reports: bool = False
    queue_policy: str = "drop_newest"
    enqueue_timeout: float = 0.0

    def __post_init__(self) -> None:
        if self.mode not in {"inline", "thread", "at_exit", "dry_run"}:
            raise ValueError(f"unknown transport mode: {self.mode}")
        if self.max_queue < 1:
            raise ValueError("max_queue must be at least 1")
        if self.wire_version not in {"auto", "1", "2"}:
            raise ValueError("wire_version must be auto, 1 or 2")
        if self.workers < 1:
            raise ValueError("workers must be at least 1")
        if self.batch_size < 1:
            raise ValueError("batch_size must be at least 1")
        if self.batch_bytes < 1:
            raise ValueError("batch_bytes must be at least 1")
        if self.wire_format not in {"auto", "event", "envelope"}:
            raise ValueError("wire_format must be auto, event or envelope")
        if self.spool_max_events < 1 or self.spool_max_bytes < 1:
            raise ValueError("spool limits must be positive")
        if self.queue_policy not in {"drop_newest", "drop_oldest"}:
            raise ValueError("queue_policy must be drop_newest or drop_oldest")
        if self.enqueue_timeout < 0:
            raise ValueError("enqueue_timeout must not be negative")


class Transport:
    def __init__(self, config: TransportConfig) -> None:
        self._config = config
        self._queue: queue.PriorityQueue[tuple[int, int, dict[str, Any]]] = (
            queue.PriorityQueue(maxsize=config.max_queue)
        )
        self._lock = threading.Lock()
        self._spool_lock = threading.Lock()
        self._sequence = itertools.count(1)
        self._generated = 0
        self._sent = 0
        self._failed = 0
        self._dropped = 0
        self._purged = 0
        self._retries = 0
        self._spooled = 0
        self._spool_in_flight = 0
        self._failures = 0
        self._active = 0
        self._attempted = 0
        self._invariant_warned = False
        self._rejected = 0
        self._never_attempted = 0
        self._http_attempts = 0
        self._last_status: Optional[int] = None
        self._last_error = ""
        self._last_retry_after: Optional[float] = None
        self._drop_reasons: dict[str, int] = {}
        self._client_reports_sent = 0
        self._client_reports_failed = 0
        self._last_flush: dict[str, Any] = {}
        self._endpoint = config.endpoint
        self._wire_version = 1 if config.wire_version == "auto" else int(config.wire_version)
        self._open_until = 0.0
        self._rate_limited_until = 0.0
        self._rate_limit_reason = ""
        self._rate_limited = 0
        self._idle = threading.Event()
        self._idle.set()
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []
        self._at_exit: list[dict[str, Any]] = []
        self._envelope_supported: Optional[bool] = None
        self._compression_supported: Optional[bool] = None
        self._spool_retry_after = 0.0
        self._spool: Optional[DiskQueue] = None
        self._open_spool()
        if config.mode == "thread":
            self._start_workers()
            atexit.register(self._flush_at_exit)
        elif config.mode == "at_exit":
            atexit.register(self.flush)

    def _open_spool(self) -> None:
        if not self._config.spool_dir:
            return
        with contextlib.suppress(Exception):
            self._spool = DiskQueue(
                self._config.spool_dir,
                max_events=self._config.spool_max_events,
                max_bytes=self._config.spool_max_bytes,
                fsync=self._config.spool_fsync,
            )
            if self._spool.stats()["events"]:
                self._idle.clear()

    def _start_workers(self) -> None:
        for index in range(self._config.workers):
            thread = threading.Thread(
                target=self._worker,
                name=f"strelton-transport-{index}",
                daemon=True,
            )
            thread.start()
            self._threads.append(thread)

    def send(
        self,
        event: dict[str, Any],
        priority: Priority = Priority.DEFAULT,
    ) -> bool:
        with self._lock:
            self._generated += 1
        if self._config.mode == "inline":
            return self._deliver_batch([event])[0]
        if self._config.mode == "at_exit":
            with self._lock:
                self._at_exit.append(event)
            return True
        if self._config.mode == "dry_run":
            with self._lock:
                self._sent += 1
            return True
        if self._stop.is_set():
            with self._lock:
                self._never_attempted += 1
            self._record_drop("shutdown_drop")
            return False
        if self._rate_limit_active():
            with self._lock:
                self._rate_limited += 1
                self._never_attempted += 1
            self._record_drop("backpressure")
            return False
        item = (int(priority), next(self._sequence), event)
        if self._enqueue(item, self._config.enqueue_timeout):
            self._idle.clear()
            return True
        if self._spool_event(event):
            return True
        if self._config.queue_policy == "drop_oldest":
            self._drop_oldest()
            if self._enqueue(item, 0.0):
                self._idle.clear()
                return True
        with self._lock:
            self._never_attempted += 1
        self._record_drop("queue_overflow")
        return False

    def _enqueue(
        self,
        item: tuple[int, int, dict[str, Any]],
        timeout: float,
    ) -> bool:
        try:
            if timeout > 0:
                self._queue.put(item, timeout=timeout)
            else:
                self._queue.put_nowait(item)
        except queue.Full:
            return False
        return True

    def _drop_oldest(self) -> None:
        try:
            _, _, _ = self._queue.get_nowait()
        except queue.Empty:
            return
        self._queue.task_done()
        with self._lock:
            self._never_attempted += 1
        self._record_drop("queue_overflow")

    def _spool_event(self, event: dict[str, Any]) -> bool:
        if self._spool is None:
            return False
        try:
            self._spool.enqueue(event)
        except Exception:
            return False
        with self._lock:
            self._spooled += 1
        self._idle.clear()
        return True

    def _record_drop(self, reason: str, count: int = 1) -> None:
        if count <= 0:
            return
        with self._lock:
            self._dropped += count
            self._drop_reasons[reason] = self._drop_reasons.get(reason, 0) + count

    def _flush_at_exit(self) -> None:
        if self._stop.is_set():
            return
        with contextlib.suppress(Exception):
            self.close(timeout=2.0)

    def flush(self, timeout: Optional[float] = None) -> bool:
        return bool(self.flush_report(timeout)["flushed"])

    def flush_report(self, timeout: Optional[float] = None) -> dict[str, Any]:
        started = time.monotonic()
        deadline = None if timeout is None else started + max(0.0, timeout)
        if self._config.mode in {"inline", "dry_run"}:
            result = self._flush_result(True, 0, 0, False)
        elif self._config.mode == "at_exit":
            result = self._flush_at_exit_report(deadline)
        else:
            wait = None if deadline is None else max(0.0, deadline - time.monotonic())
            self._idle.wait(wait)
            queued = self._queue.qsize()
            spool_events = self._spool_stats()["events"]
            remaining = queued + spool_events
            with self._lock:
                active = self._active
            flushed = remaining == 0 and active == 0
            timed_out = (
                deadline is not None
                and not flushed
                and time.monotonic() >= deadline
            )
            result = self._flush_result(flushed, remaining, queued, timed_out)
            result["spool_events"] = spool_events
            result["active"] = active
        with self._lock:
            drop_reasons = dict(self._drop_reasons)
        if self._config.client_reports:
            self._send_client_report()
        stats = self.stats()
        result["dropped"] = stats["dropped"]
        result["drop_reasons"] = drop_reasons
        result["elapsed"] = round(time.monotonic() - started, 4)
        result["ok"] = result["flushed"]
        with self._lock:
            self._last_flush = dict(result)
        return result

    def _flush_result(
        self,
        flushed: bool,
        remaining: int,
        queued: int,
        timed_out: bool,
    ) -> dict[str, Any]:
        return {
            "flushed": flushed,
            "remaining": remaining,
            "queued": queued,
            "timed_out": timed_out,
        }

    def _flush_at_exit_report(self, deadline: Optional[float]) -> dict[str, Any]:
        while deadline is None or time.monotonic() < deadline:
            with self._lock:
                if not self._at_exit:
                    break
                batch = self._at_exit[: self._config.batch_size]
            self._deliver_batch(batch)
            with self._lock:
                del self._at_exit[: len(batch)]
        while self._spool_pending() and (
            deadline is None or time.monotonic() < deadline
        ):
            if not self._drain_spool():
                break
        with self._lock:
            queued = len(self._at_exit)
        spool_events = self._spool_stats()["events"]
        remaining = queued + spool_events
        timed_out = (
            deadline is not None
            and remaining > 0
            and time.monotonic() >= deadline
        )
        result = self._flush_result(remaining == 0, remaining, queued, timed_out)
        result["spool_events"] = spool_events
        result["active"] = 0
        return result

    def _spool_stats(self) -> dict[str, int]:
        if self._spool is None:
            return {"events": 0, "bytes": 0}
        try:
            stats = self._spool.stats()
        except Exception:
            return {"events": 0, "bytes": 0}
        return {"events": int(stats["events"]), "bytes": int(stats["bytes"])}

    def close(self, timeout: Optional[float] = 5.0) -> dict[str, Any]:
        result = self.flush_report(timeout)
        if self._config.mode == "thread":
            self._stop.set()
            for thread in self._threads:
                thread.join(timeout)
            self._threads.clear()
        else:
            self._stop.set()
        remaining = self._queue.qsize() + self._spool_stats()["events"]
        with self._lock:
            remaining += len(self._at_exit)
        if remaining:
            self._record_drop("shutdown_drop", remaining)
            if self._config.client_reports:
                self._send_client_report()
            while True:
                try:
                    self._queue.get_nowait()
                except queue.Empty:
                    break
                else:
                    self._queue.task_done()
            with self._lock:
                self._at_exit.clear()
            if self._spool is not None:
                with contextlib.suppress(Exception):
                    self._spool.purge()
            self._idle.set()
        result["shutdown_remaining"] = remaining
        result["stopped"] = True
        return result

    def after_fork(self) -> None:
        self._lock = threading.Lock()
        self._spool_lock = threading.Lock()
        self._queue = queue.PriorityQueue(maxsize=self._config.max_queue)
        self._sequence = itertools.count(1)
        self._stop = threading.Event()
        self._idle = threading.Event()
        self._idle.set()
        self._active = 0
        self._threads = []
        self._at_exit = []
        self._generated = 0
        self._sent = 0
        self._failed = 0
        self._dropped = 0
        self._purged = 0
        self._retries = 0
        self._spooled = 0
        self._spool_in_flight = 0
        self._failures = 0
        self._attempted = 0
        self._invariant_warned = False
        self._rejected = 0
        self._never_attempted = 0
        self._http_attempts = 0
        self._last_status = None
        self._last_error = ""
        self._last_retry_after = None
        self._drop_reasons = {}
        self._client_reports_sent = 0
        self._client_reports_failed = 0
        self._last_flush = {}
        self._endpoint = self._config.endpoint
        self._rate_limited = 0
        self._rate_limited_until = 0.0
        self._rate_limit_reason = ""
        self._open_until = 0.0
        self._wire_version = (
            1
            if self._config.wire_version == "auto"
            else int(self._config.wire_version)
        )
        self._envelope_supported = None
        self._compression_supported = None
        self._spool = None
        self._spool_retry_after = 0.0
        self._open_spool()
        if self._config.mode == "thread":
            self._start_workers()

    def stats(self) -> dict[str, Any]:
        spool = self._spool_stats()
        with self._lock:
            queue_depth = self._queue.qsize()
            at_exit = len(self._at_exit)
            spool_events = max(0, spool["events"] - self._spool_in_flight)
            queued = queue_depth + at_exit + spool_events
            in_flight = self._active
            accounted = (
                self._sent + self._dropped + self._rejected + queued + in_flight
            )
            result = {
                "generated": self._generated,
                "delivered": self._sent,
                "sent": self._sent,
                "failed": self._failed,
                "dropped": self._dropped,
                "purged": self._purged,
                "retries": self._retries,
                "queued": queued,
                "queue_depth": queue_depth,
                "at_exit": at_exit,
                "active": self._active,
                "in_flight": in_flight,
                "spooled": self._spooled,
                "spool_events": spool_events,
                "spool_in_flight": self._spool_in_flight,
                "spool_bytes": spool["bytes"],
                "remaining": queued,
                "pending": queued + in_flight,
                "accounted": accounted,
                "balanced": self._generated == accounted,
                "attempted": self._attempted,
                "rejected": self._rejected,
                "never_attempted": self._never_attempted,
                "http_attempts": self._http_attempts,
                "last_status": self._last_status,
                "last_error": self._last_error,
                "last_retry_after": self._last_retry_after,
                "drop_reasons": dict(self._drop_reasons),
                "client_reports_sent": self._client_reports_sent,
                "client_reports_failed": self._client_reports_failed,
                "last_flush": dict(self._last_flush),
                "workers": self._config.workers,
                "batch_size": self._config.batch_size,
                "wire_format": self._config.wire_format,
                "wire_version": self._wire_version,
                "rate_limited": self._rate_limited,
                "rate_limited_for": max(
                    0.0, round(self._rate_limited_until - time.monotonic(), 3)
                ),
                "rate_limit_reason": self._rate_limit_reason,
                "queue_policy": self._config.queue_policy,
            }
            if not result["balanced"] and not self._invariant_warned:
                self._invariant_warned = True
                _LOGGER.warning(
                    "transport counter invariant broken: generated=%s accounted=%s",
                    result["generated"],
                    result["accounted"],
                )
            return result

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
        if self._spool is not None:
            purged += self._spool.purge()
        if purged:
            self._record_drop("purged", purged)
        return purged

    def _worker(self) -> None:
        while not self._stop.is_set():
            try:
                _, _, event = self._queue.get(timeout=0.1)
            except queue.Empty:
                if self._drain_spool():
                    continue
                self._maybe_idle()
                continue
            if event.get("__stop__"):
                self._queue.task_done()
                return
            batch = [event]
            while len(batch) < self._config.batch_size:
                try:
                    _, _, following = self._queue.get_nowait()
                except queue.Empty:
                    break
                if following.get("__stop__"):
                    self._queue.task_done()
                    break
                batch.append(following)
            with self._lock:
                self._active += 1
            try:
                self._deliver_batch(batch)
            finally:
                for _ in batch:
                    self._queue.task_done()
                with self._lock:
                    self._active -= 1
                self._maybe_idle()

    def _drain_spool(self) -> bool:
        if self._spool is None:
            return False
        if not self._spool_lock.acquire(blocking=False):
            return False
        try:
            if time.monotonic() < self._spool_retry_after:
                return False
            try:
                items = self._spool.peek(self._config.batch_size)
            except Exception:
                return False
            if not items:
                return False
            with self._lock:
                self._active += 1
                self._spool_in_flight += len(items)
            try:
                _, permanent, results = self._deliver_batch(
                    [item.payload for item in items],
                    record_failure=False,
                )
                for item, delivered in zip(items, results):
                    if delivered or permanent:
                        self._ack_spool(item)
                if not any(results) and not permanent:
                    self._spool_retry_after = time.monotonic() + 0.5
            finally:
                with self._lock:
                    self._active -= 1
                    self._spool_in_flight -= len(items)
                self._maybe_idle()
            return True
        finally:
            self._spool_lock.release()

    def _ack_spool(self, item: QueueItem) -> None:
        if self._spool is None:
            return
        with contextlib.suppress(Exception):
            self._spool.ack(item)

    def _maybe_idle(self) -> None:
        with self._lock:
            if (
                self._queue.empty()
                and self._active == 0
                and not self._spool_pending()
            ):
                self._idle.set()

    def _spool_pending(self) -> bool:
        if self._spool is None:
            return False
        try:
            return self._spool.stats()["events"] > 0
        except Exception:
            return False

    def _deliver_batch(
        self,
        events: list[dict[str, Any]],
        *,
        record_failure: bool = True,
    ) -> tuple[bool, bool, list[bool]]:
        if not events:
            return True, False, []
        if self._rate_limit_active():
            with self._lock:
                self._rate_limited += len(events)
                self._never_attempted += len(events)
            if record_failure:
                self._record_drop("backpressure", len(events))
            return False, False, [False] * len(events)
        if self._breaker_open():
            with self._lock:
                self._failed += len(events)
                self._never_attempted += len(events)
            if record_failure:
                self._record_drop("backpressure", len(events))
            return False, False, [False] * len(events)
        with self._lock:
            self._attempted += len(events)
        ok, permanent, results = self._send_batch(events)
        sent = sum(1 for result in results if result)
        failed = len(events) - sent
        retryable_dropped = 0
        with self._lock:
            self._sent += sent
            if failed:
                self._failed += failed
                if permanent:
                    self._rejected += failed
                else:
                    retryable_dropped = failed
                    self._failures += 1
                    if self._failures >= self._config.breaker_threshold:
                        self._open_until = time.monotonic() + self._config.breaker_reset
            else:
                self._failures = 0
        if retryable_dropped and record_failure:
            self._record_drop("send_failed", retryable_dropped)
        return ok, permanent, results

    def _breaker_open(self) -> bool:
        if self._open_until <= time.monotonic():
            return False
        with self._lock:
            return self._open_until > time.monotonic()

    def _rate_limit_active(self) -> bool:
        if self._rate_limited_until <= time.monotonic():
            return False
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

    def _send_batch(
        self, events: list[dict[str, Any]]
    ) -> tuple[bool, bool, list[bool]]:
        if not events:
            return True, False, []
        if self._config.wire_format == "event" or (
            len(events) == 1 and self._config.wire_format != "envelope"
        ):
            return self._send_individual(events)
        if self._envelope_supported is False:
            return self._send_individual(events)
        sizes = [_encoded_size(event) for event in events]
        if len(events) > 1 and sum(sizes) > self._config.batch_bytes:
            midpoint = max(1, len(events) // 2)
            first = self._send_batch(events[:midpoint])
            second = self._send_batch(events[midpoint:])
            return (
                first[0] and second[0],
                first[1] and second[1],
                first[2] + second[2],
            )
        ok, _, status = self._send_envelope_with_retry(events)
        if ok:
            return True, False, [True] * len(events)
        if self._config.wire_format == "auto" and status in _ENVELOPE_FALLBACK:
            self._envelope_supported = False
            return self._send_individual(events)
        return self._send_individual(events, retries=0)

    def _send_individual(
        self,
        events: list[dict[str, Any]],
        retries: Optional[int] = None,
    ) -> tuple[bool, bool, list[bool]]:
        results: list[bool] = []
        permanent = True
        for event in events:
            sent, failed_permanently = self._send_with_retry(event, retries)
            results.append(sent)
            if not sent and not failed_permanently:
                permanent = False
        return all(results), permanent, results

    def _send_with_retry(
        self,
        event: dict[str, Any],
        retries: Optional[int] = None,
    ) -> tuple[bool, bool]:
        limit = self._config.max_retries if retries is None else retries
        attempts = max(0, limit) + 1
        for attempt in range(attempts):
            if self._rate_limit_active():
                return False, False
            ok, retry_after, retryable = self._post(event)
            if ok:
                return True, False
            if not retryable:
                return False, True
            if attempt + 1 >= attempts:
                return False, False
            if retry_after is not None and retry_after > 5.0:
                return False, False
            self._backoff(attempt, retry_after)
        return False, False

    def _send_envelope_with_retry(
        self, events: list[dict[str, Any]]
    ) -> tuple[bool, bool, int]:
        attempts = max(0, self._config.max_retries) + 1
        for attempt in range(attempts):
            if self._rate_limit_active():
                return False, False, 0
            ok, retry_after, retryable, status = self._post_envelope(events)
            if ok:
                return True, False, status
            if not retryable:
                return False, True, status
            if attempt + 1 >= attempts:
                return False, False, status
            if retry_after is not None and retry_after > 5.0:
                return False, False, status
            self._backoff(attempt, retry_after)
        return False, False, 0

    def _backoff(self, attempt: int, retry_after: Optional[float]) -> None:
        delay = min(
            self._config.max_backoff,
            self._config.base_backoff * (2**attempt),
        )
        delay *= 0.5 + random.random()
        if retry_after is not None:
            delay = max(delay, retry_after + 0.01)
        time.sleep(delay)
        with self._lock:
            self._retries += 1

    def _post(self, event: dict[str, Any]) -> tuple[bool, Optional[float], bool]:
        try:
            payload = json.dumps(event, separators=(",", ":")).encode("utf-8")
        except Exception:
            return False, None, False
        return self._post_bytes(
            payload,
            content_type="application/json",
            event_id=event.get("event_id"),
            batch_size=1,
            compressed=False,
        )[:3]

    def _post_envelope(
        self, events: list[dict[str, Any]]
    ) -> tuple[bool, Optional[float], bool, int]:
        payload = _encode_envelope(events)
        compressed = bool(self._config.compress) and self._compression_supported is not False
        result = self._post_bytes(
            payload,
            content_type=_ENVELOPE_TYPE,
            event_id=events[0].get("event_id") if events else None,
            batch_size=len(events),
            compressed=compressed,
        )
        if not result[0] and compressed and result[3] in {400, 415}:
            self._compression_supported = False
            result = self._post_bytes(
                payload,
                content_type=_ENVELOPE_TYPE,
                event_id=events[0].get("event_id") if events else None,
                batch_size=len(events),
                compressed=False,
            )
        return result

    def _post_bytes(
        self,
        payload: bytes,
        *,
        content_type: str,
        event_id: Any,
        batch_size: int,
        compressed: bool,
    ) -> tuple[bool, Optional[float], bool, int]:
        headers = {
            "Accept": (
                _ENVELOPE_TYPE
                if content_type == _ENVELOPE_TYPE
                else "application/json"
            ),
            "Content-Type": content_type,
            "User-Agent": f"strelton-python/{__version__}",
            "X-Strelton-Wire": str(self._wire_version),
            "X-Strelton-Wire-Supported": "1,2",
            "X-Strelton-Batch-Size": str(batch_size),
        }
        if event_id:
            headers["X-Strelton-Event-Id"] = str(event_id)
        if compressed:
            payload = gzip.compress(payload)
            headers["Content-Encoding"] = "gzip"
        headers.update(self._config.headers)
        result = self._request(self._endpoint, payload, headers)
        if (
            not result[0]
            and result[3] in {404, 405}
            and self._endpoint.endswith("/envelope/")
        ):
            self._endpoint = self._endpoint[:-1]
            result = self._request(self._endpoint, payload, headers)
        return result

    def _request(
        self,
        endpoint: str,
        payload: bytes,
        headers: dict[str, str],
    ) -> tuple[bool, Optional[float], bool, int]:
        request = urllib.request.Request(
            endpoint,
            data=payload,
            headers=headers,
            method="POST",
        )
        with self._lock:
            self._http_attempts += 1
        try:
            with _suppress_http_requests(), urllib.request.urlopen(
                request,
                timeout=self._config.timeout,
            ) as response:
                self._negotiate_wire(response.headers.get("X-Strelton-Wire"))
                status = int(response.status)
                with self._lock:
                    self._last_status = status
                    self._last_error = ""
                    self._last_retry_after = None
                return 200 <= status < 300, None, False, status
        except urllib.error.HTTPError as exc:
            retry_after = _retry_after(exc.headers.get("Retry-After"))
            header = None
            for name, value in exc.headers.items():
                if name.lower().endswith("rate-limits"):
                    header = value
                    break
            header_seconds = _rate_limit_seconds(header)
            if exc.code == 429 or header_seconds is not None:
                seconds = max(retry_after or 0.0, header_seconds or 0.0)
                if seconds > 0:
                    self._apply_rate_limit(seconds, f"http_{exc.code}")
            with self._lock:
                self._last_status = int(exc.code)
                self._last_error = f"http_{exc.code}"
                self._last_retry_after = retry_after
            return False, retry_after, _retryable_status(exc.code), exc.code
        except Exception as exc:
            with self._lock:
                self._last_status = None
                self._last_error = type(exc).__name__
                self._last_retry_after = None
            return False, None, True, 0

    def _send_client_report(self) -> bool:
        with self._lock:
            if not self._drop_reasons:
                return True
            snapshot = dict(self._drop_reasons)
        payload = _encode_client_report(snapshot)
        compressed = bool(self._config.compress) and self._compression_supported is not False
        result = self._post_bytes(
            payload,
            content_type=_ENVELOPE_TYPE,
            event_id=None,
            batch_size=0,
            compressed=compressed,
        )
        if not result[0] and compressed and result[3] in {400, 415}:
            self._compression_supported = False
            result = self._post_bytes(
                payload,
                content_type=_ENVELOPE_TYPE,
                event_id=None,
                batch_size=0,
                compressed=False,
            )
        with self._lock:
            if result[0]:
                self._client_reports_sent += 1
                for reason, count in snapshot.items():
                    remaining = self._drop_reasons.get(reason, 0) - count
                    if remaining > 0:
                        self._drop_reasons[reason] = remaining
                    else:
                        self._drop_reasons.pop(reason, None)
            else:
                self._client_reports_failed += 1
        return bool(result[0])

    def _negotiate_wire(self, value: Optional[str]) -> None:
        if value not in {"1", "2"}:
            return
        version = int(value)
        if self._config.wire_version == "1":
            return
        if self._config.wire_version == "2" and version != 1:
            return
        self._wire_version = version


def _encoded_size(event: dict[str, Any]) -> int:
    try:
        payload = _normalize_envelope_payload(event)
        return len(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    except Exception:
        return 0


_ENVELOPE_ITEM_TYPES = {
    "transaction": "transaction",
    "span": "span",
    "session": "session",
    "sessions": "sessions",
    "check_in": "check_in",
    "checkin": "check_in",
    "profile": "profile",
    "profiling": "profile",
    "replay": "replay_event",
    "replay_event": "replay_event",
    "client_report": "client_report",
}


def _envelope_item_type(event: dict[str, Any]) -> str:
    for key in ("event_type", "type"):
        value = str(event.get(key, "")).strip().lower()
        if value in _ENVELOPE_ITEM_TYPES:
            return _ENVELOPE_ITEM_TYPES[value]
    return "event"


def _attachment_parts(
    event: dict[str, Any],
) -> tuple[dict[str, Any], list[tuple[str, str, bytes]]]:
    attachments = event.get("attachments")
    if not isinstance(attachments, list):
        return event, []
    kept: list[Any] = []
    emitted: list[tuple[str, str, bytes]] = []
    for attachment in attachments:
        if not isinstance(attachment, dict):
            kept.append(attachment)
            continue
        data = attachment.get("data")
        if not isinstance(data, str) or not data:
            kept.append(attachment)
            continue
        try:
            raw = base64.b64decode(data, validate=True)
        except Exception:
            kept.append(attachment)
            continue
        if not raw:
            kept.append(attachment)
            continue
        name = str(attachment.get("name") or "attachment")
        name = name.replace("\\", "/").rsplit("/", 1)[-1] or "attachment"
        content_type = str(
            attachment.get("content_type") or "application/octet-stream"
        )
        emitted.append((name, content_type, raw))
    if not emitted:
        return event, []
    payload = dict(event)
    if kept:
        payload["attachments"] = kept
    else:
        payload.pop("attachments", None)
    return payload, emitted


_SESSION_STATUSES = frozenset({"ok", "exited", "crashed", "abnormal"})
_SESSION_STATUS_ALIASES = {
    "errored": "exited",
    "error": "exited",
    "failed": "exited",
    "aborted": "abnormal",
    "timeout": "abnormal",
}


def _timestamp_seconds(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        text = value.strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            pass
        else:
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.timestamp()
    return time.time()


def _format_timestamp(value: Any) -> str:
    seconds = _timestamp_seconds(value)
    try:
        moment = datetime.fromtimestamp(seconds, timezone.utc)
    except (OverflowError, OSError, ValueError):
        moment = datetime.now(timezone.utc)
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _normalize_session(payload: dict[str, Any]) -> dict[str, Any]:
    result = dict(payload)
    sid = result.get("sid") or result.get("session_id")
    if sid:
        result["sid"] = str(sid)
    did = result.get("did") or result.get("server_name")
    process = result.get("process")
    if not did and isinstance(process, dict):
        did = process.get("process_id") or process.get("pid")
    if not did:
        did = sid
    if did:
        result["did"] = str(did)
    result["init"] = bool(result.get("init", True))
    duration = result.get("duration")
    duration_value = (
        max(0.0, float(duration)) if isinstance(duration, (int, float)) else 0.0
    )
    result["duration"] = duration_value
    timestamp = _timestamp_seconds(result.get("timestamp"))
    started = result.get("started")
    if started is None:
        started = timestamp - duration_value
    result["timestamp"] = _format_timestamp(timestamp)
    result["started"] = _format_timestamp(started)
    raw_status = result.get("status")
    status_key = str(raw_status) if raw_status is not None else ""
    status = _SESSION_STATUS_ALIASES.get(status_key, status_key)
    if status not in _SESSION_STATUSES:
        status = "ok"
    result["status"] = status
    errors = result.get("errors")
    try:
        error_count = max(0, int(errors)) if errors is not None else 0
    except (TypeError, ValueError):
        error_count = 0
    if status_key in {"errored", "error", "failed"} and error_count == 0:
        error_count = 1
    if error_count:
        result["errors"] = error_count
    else:
        result.pop("errors", None)
    attrs = result.get("attrs")
    normalized_attrs = dict(attrs) if isinstance(attrs, dict) else {}
    for key in ("release", "environment"):
        value = result.get(key)
        if value and key not in normalized_attrs:
            normalized_attrs[key] = value
    if normalized_attrs:
        result["attrs"] = normalized_attrs
    else:
        result.pop("attrs", None)
    return result


def _normalize_check_in(payload: dict[str, Any]) -> dict[str, Any]:
    result = dict(payload)
    environment = result.get("check_in_environment")
    if environment and not result.get("environment"):
        result["environment"] = environment
    return result


def _normalize_envelope_payload(event: dict[str, Any]) -> dict[str, Any]:
    item_type = _envelope_item_type(event)
    if item_type == "session":
        return _normalize_session(event)
    if item_type == "check_in":
        return _normalize_check_in(event)
    return event


def _encode_envelope(events: list[dict[str, Any]]) -> bytes:
    header = {
        "event_id": str(events[0].get("event_id") or uuid.uuid4().hex),
        "sent_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "sdk": {"name": "strelton-python", "version": __version__},
    }
    chunks = [json.dumps(header, separators=(",", ":")).encode("utf-8")]
    for event in events:
        payload, attachments = _attachment_parts(_normalize_envelope_payload(event))
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        item = {"type": _envelope_item_type(payload), "length": len(body)}
        chunks.append(json.dumps(item, separators=(",", ":")).encode("utf-8"))
        chunks.append(body)
        for name, content_type, data in attachments:
            attachment_item = {
                "type": "attachment",
                "length": len(data),
                "filename": name,
                "content_type": content_type,
                "attachment_type": "event.attachment",
            }
            chunks.append(
                json.dumps(attachment_item, separators=(",", ":")).encode("utf-8")
            )
            chunks.append(data)
    return b"\n".join(chunks) + b"\n"


def _encode_client_report(reasons: dict[str, int]) -> bytes:
    body = json.dumps(
        {
            "timestamp": time.time(),
            "discarded_events": [
                {"reason": reason, "category": "default", "quantity": count}
                for reason, count in sorted(reasons.items())
            ],
        },
        separators=(",", ":"),
    ).encode("utf-8")
    header = {
        "event_id": uuid.uuid4().hex,
        "sent_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "sdk": {"name": "strelton-python", "version": __version__},
    }
    item = {"type": "client_report", "length": len(body)}
    return b"\n".join(
        (
            json.dumps(header, separators=(",", ":")).encode("utf-8"),
            json.dumps(item, separators=(",", ":")).encode("utf-8"),
            body,
        )
    ) + b"\n"


def _retryable_status(status: int) -> bool:
    return status in {408, 425, 429} or 500 <= status <= 599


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
    return max(0.0, min(seconds, 3600.0))


__all__ = ["Priority", "Transport", "TransportConfig"]
