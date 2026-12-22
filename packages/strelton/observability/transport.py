from __future__ import annotations

import atexit
import base64
import contextlib
import gzip
import http.client
import itertools
import logging
import os
import queue
import random
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import IntEnum
from typing import Any, Callable, Optional

from strelton import __version__, _json

from .diskqueue import DiskQueue, QueueItem
from .tracing import _suppress_http_requests

_LOGGER = logging.getLogger("strelton.transport")
_ENVELOPE_FALLBACK = frozenset({400, 404, 405, 413, 415, 422})
_ENVELOPE_TYPE = "application/x-strelton-envelope"
_FINALIZED_KEY = "__strelton_finalized__"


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
    retry_budget: float = 0.1
    retry_budget_min: int = 10
    adaptive_concurrency: bool = True
    base_backoff: float = 0.05
    max_backoff: float = 1.0
    breaker_threshold: int = 5
    breaker_reset: float = 5.0
    headers: dict[str, str] = field(default_factory=dict)
    key: str = field(default="", repr=False)
    wire_version: str = "auto"
    envelope_type: str = _ENVELOPE_TYPE
    workers: int = 4
    batch_size: int = 64
    batch_bytes: int = 512 * 1024
    batch_window: float = 0.02
    adaptive_batching: bool = True
    adaptive_immediate_depth: int = 1
    adaptive_hysteresis: int = 1
    reuse_connections: bool = True
    compress: bool = True
    wire_format: str = "envelope"
    spool_dir: str = ""
    spool_per_pid: bool = False
    spool_max_events: int = 100000
    spool_max_bytes: int = 100 * 1024 * 1024
    spool_fsync: bool = False
    client_reports: bool = True
    queue_policy: str = "drop_newest"
    enqueue_timeout: float = 0.0
    spool_on_overflow: bool = True
    collect_queue_wait: bool = False
    queue_encoding: str = "auto"
    queue_compact_after: int = 16
    queue_compact_min_bytes: int = 2048
    queue_wait_sample_limit: int = 4096
    finalize: Optional[Callable[[dict[str, Any]], dict[str, Any]]] = field(default=None, repr=False)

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
        if self.batch_window < 0:
            raise ValueError("batch_window must not be negative")
        if self.adaptive_immediate_depth < 0:
            raise ValueError("adaptive_immediate_depth must not be negative")
        if self.adaptive_hysteresis < 1:
            raise ValueError("adaptive_hysteresis must be at least 1")
        if self.wire_format not in {"auto", "event", "envelope"}:
            raise ValueError("wire_format must be auto, event or envelope")
        if not self.envelope_type.startswith("application/"):
            raise ValueError("envelope_type must be an application media type")
        if self.spool_max_events < 1 or self.spool_max_bytes < 1:
            raise ValueError("spool limits must be positive")
        if self.queue_policy not in {"drop_newest", "drop_oldest"}:
            raise ValueError("queue_policy must be drop_newest or drop_oldest")
        if self.enqueue_timeout < 0:
            raise ValueError("enqueue_timeout must not be negative")
        if self.queue_encoding not in {"auto", "off", "zlib"}:
            raise ValueError("queue_encoding must be auto, off or zlib")
        if self.queue_compact_after < 0:
            raise ValueError("queue_compact_after must not be negative")
        if self.queue_compact_min_bytes < 0:
            raise ValueError("queue_compact_min_bytes must not be negative")
        if self.queue_wait_sample_limit < 1:
            raise ValueError("queue_wait_sample_limit must be positive")


class Transport:
    def __init__(self, config: TransportConfig) -> None:
        self._config = config
        self._finalize = config.finalize
        self._queue: queue.PriorityQueue[tuple[int, int, dict[str, Any] | bytes]] = (
            queue.PriorityQueue(maxsize=config.max_queue)
        )
        self._lock = threading.Lock()
        self._batch_lock = threading.Lock()
        self._adaptive_mode = "batch"
        self._adaptive_candidate = self._adaptive_mode
        self._adaptive_streak = 0
        self._adaptive_switches = 0
        self._last_batch_limit = self._config.batch_size
        self._last_batch_window = self._config.batch_window
        self._connections = threading.local()
        self._connection_registry: list[http.client.HTTPConnection] = []
        self._connection_registry_lock = threading.Lock()
        self._connections_opened = 0
        self._connection_reuses = 0
        self._finalize_lock = threading.Lock()
        self._spool_lock = threading.Lock()
        self._spool_handoff: Optional[queue.Queue[dict[str, Any] | bytes]] = None
        self._spool_stop = threading.Event()
        self._spool_thread: Optional[threading.Thread] = None
        self._spool_handoff_dropped = 0
        self._sequence = itertools.count(1)
        self._generated = 0
        self._admitted = 0
        self._sent = 0
        self._failed = 0
        self._dropped = 0
        self._purged = 0
        self._retries = 0
        self._retry_tokens = float(self._config.retry_budget_min)
        self._retry_tokens_max = max(self._config.retry_budget_min, 1000)
        self._concurrency_limit = max(1, self._config.workers)
        self._concurrency_successes = 0
        self._concurrency_cv = threading.Condition()
        self._inflight_deliveries = 0
        self._spooled = 0
        self._spool_in_flight = 0
        self._failures = 0
        self._active = 0
        self._attempted = 0
        self._invariant_warned = False
        self._rejected = 0
        self._filtered = 0
        self._never_attempted = 0
        self._http_attempts = 0
        self._http_initial = 0
        self._http_retries = 0
        self._http_accepted = 0
        self._server_events = 0
        self._http_bytes = 0
        self._serialized = 0
        self._batches = 0
        self._batch_events = 0
        self._full_batches = 0
        self._partial_batches = 0
        self._partial_batch_reasons: dict[str, int] = {}
        self._queue_admitted = 0
        self._queue_rejected = 0
        self._duplicates = 0
        self._enqueue_times: dict[int, float] = {}
        self._queue_wait_total = 0.0
        self._queue_wait_max = 0.0
        self._queue_wait_count = 0
        self._queue_wait_samples: Optional[list[float]] = [] if config.collect_queue_wait else None
        self._queue_encoded = 0
        self._queue_decoded = 0
        self._queue_raw_bytes = 0
        self._queue_compact_bytes = 0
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
        self._breaker_opens = 0
        self._rate_limited_until = 0.0
        self._rate_limit_reason = ""
        self._rate_limited = 0
        self._idle = threading.Event()
        self._idle.set()
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []
        self._at_exit: list[dict[str, Any] | bytes] = []
        self._envelope_supported: Optional[bool] = None
        self._compression_supported: Optional[bool] = None
        self._spool_retry_after = 0.0
        self._spool: Optional[DiskQueue] = None
        self._spool_explicit = bool(config.spool_dir)
        self._spool_recovered = 0
        self._open_spool()
        if config.mode == "thread":
            self._start_spool_writer()
            self._start_workers()
            atexit.register(self._flush_at_exit)
        elif config.mode == "at_exit":
            atexit.register(self._flush_at_exit)

    def _open_spool(self) -> None:
        if not self._config.spool_dir:
            if not self._config.spool_on_overflow:
                return
            import tempfile

            self._config.spool_dir = tempfile.mkdtemp(prefix="strelton-spool-")
        spool_dir = self._config.spool_dir
        if spool_dir and self._config.spool_per_pid:
            spool_dir = os.path.join(spool_dir, str(os.getpid()))
        try:
            self._spool = DiskQueue(
                spool_dir,
                max_events=self._config.spool_max_events,
                max_bytes=self._config.spool_max_bytes,
                fsync=self._config.spool_fsync,
                lock=self._spool_explicit,
            )
        except Exception as exc:
            _LOGGER.warning("spool unavailable at %s: %s", self._config.spool_dir, exc)
            return
        self._spool_recovered = int(self._spool.stats()["events"])
        if self._spool_recovered:
            self._idle.clear()

    def _start_spool_writer(self) -> None:
        if self._spool is None or self._spool_thread is not None:
            return
        self._spool_stop.clear()
        self._spool_handoff = queue.Queue(
            maxsize=max(256, min(100_000, self._config.spool_max_events))
        )
        self._spool_thread = threading.Thread(
            target=self._spool_writer,
            name="strelton-spool",
            daemon=True,
        )
        self._spool_thread.start()

    def _spool_writer(self) -> None:
        handoff = self._spool_handoff
        if handoff is None:
            return
        drained = 0
        while True:
            try:
                event = handoff.get(timeout=0.1)
            except queue.Empty:
                if self._spool_stop.is_set():
                    return
                continue
            try:
                if self._spool is None:
                    raise RuntimeError("spool unavailable")
                prepared = self._finalize_one(self._decode_queue_payload(event))
                if prepared is None:
                    raise ValueError("finalize failed")
                self._spool.enqueue(prepared)
                with self._lock:
                    self._spooled += 1
            except Exception:
                with self._lock:
                    self._spool_handoff_dropped += 1
                self._record_drop("spool_overflow")
            finally:
                drained += 1
                handoff.task_done()
                if handoff.unfinished_tasks == 0:
                    self._maybe_idle()
                if drained % 64 == 0:
                    time.sleep(0)

    def _handoff_spool_event(self, event: dict[str, Any]) -> bool:
        handoff = self._spool_handoff
        if handoff is None:
            return False
        prepared = self._finalize_one(event)
        if prepared is None:
            return False
        try:
            handoff.put_nowait(prepared)
        except queue.Full:
            return False
        if self._idle.is_set():
            self._idle.clear()
        return True

    def _stop_spool_writer(self, deadline: Optional[float]) -> bool:
        thread = self._spool_thread
        if thread is None:
            return True
        self._spool_stop.set()
        timeout = None if deadline is None else max(0.0, deadline - time.monotonic())
        thread.join(timeout)
        if thread.is_alive():
            return False
        self._spool_thread = None
        return True

    @property
    def mode(self) -> str:
        return self._config.mode

    def set_finalizer(self, finalize: Optional[Callable[[dict[str, Any]], dict[str, Any]]]) -> None:
        self._finalize = finalize

    def queue_depth(self) -> int:
        return self._queue.qsize()

    def _start_workers(self) -> None:
        for index in range(self._config.workers):
            thread = threading.Thread(
                target=self._worker,
                name=f"strelton-transport-{index}",
                daemon=True,
            )
            thread.start()
            self._threads.append(thread)

    def can_accept(self) -> bool:
        if self._config.mode in {"inline", "at_exit", "dry_run"}:
            return True
        if self._stop.is_set():
            return False
        if self._open_until > time.monotonic() or self._rate_limited_until > time.monotonic():
            handoff = self._spool_handoff
            return handoff is not None and not handoff.full()
        if not self._queue.full():
            return True
        if self._config.queue_policy == "drop_oldest":
            return True
        handoff = self._spool_handoff
        return handoff is not None and not handoff.full()

    def rejection_reason(self) -> str:
        if self._stop.is_set():
            return "shutdown"
        if self._open_until > time.monotonic():
            return "breaker_open"
        if self._rate_limited_until > time.monotonic():
            return "rate_limited"
        return "queue_full"

    def under_pressure(self) -> bool:
        if self._config.mode in {"inline", "at_exit", "dry_run"}:
            return False
        maxsize = self._queue.maxsize
        return bool(maxsize) and self._queue.qsize() * 2 >= maxsize

    def reject(self, reason: str) -> None:
        with self._lock:
            self._generated += 1
            self._never_attempted += 1
            self._queue_rejected += 1
            self._rejected += 1
            self._drop_reasons[reason] = self._drop_reasons.get(reason, 0) + 1

    def send(
        self,
        event: dict[str, Any],
        priority: Priority = Priority.DEFAULT,
    ) -> bool:
        with self._lock:
            self._generated += 1
        if self._config.mode == "inline":
            result = self._deliver_batch([event])[0]
            dropped = bool(event.get("_dropped"))
            with self._lock:
                if not dropped:
                    self._admitted += 1
            return result and not dropped
        if self._config.mode == "at_exit":
            payload = self._encode_queue_payload(event, force=True)
            with self._lock:
                self._at_exit.append(payload)
                self._admitted += 1
            return True
        if self._config.mode == "dry_run":
            finalized, _, dropped_indexes = self._finalize_batch([event])
            with self._lock:
                self._generated = max(0, self._generated - len(dropped_indexes))
                self._sent += len(finalized)
                self._admitted += len(finalized)
            return not dropped_indexes
        if self._stop.is_set():
            with self._lock:
                self._never_attempted += 1
                self._queue_rejected += 1
            self._record_drop("shutdown_drop")
            return False
        if self._config.collect_queue_wait:
            with self._lock:
                sequence = next(self._sequence)
                self._enqueue_times[sequence] = time.monotonic()
        else:
            sequence = next(self._sequence)
        try:
            priority_value = int(priority)
        except Exception:
            priority_value = int(Priority.DEFAULT)
        item = (priority_value, sequence, self._encode_queue_payload(event))
        if self._enqueue(item, self._config.enqueue_timeout):
            with self._lock:
                self._queue_admitted += 1
                self._admitted += 1
            if self._idle.is_set():
                self._idle.clear()
            return True
        self._forget_enqueue_time(sequence)
        if self._handoff_spool_event(event):
            with self._lock:
                self._queue_admitted += 1
                self._admitted += 1
            return True
        if self._config.queue_policy == "drop_oldest":
            self._drop_oldest()
            if self._enqueue(item, 0.0):
                with self._lock:
                    self._queue_admitted += 1
                    self._admitted += 1
                if self._idle.is_set():
                    self._idle.clear()
                return True
        with self._lock:
            self._never_attempted += 1
            self._queue_rejected += 1
        self._record_drop("queue_overflow")
        return False

    def _encode_queue_payload(
        self,
        event: dict[str, Any],
        *,
        force: bool = False,
    ) -> dict[str, Any] | bytes:
        encoding = self._config.queue_encoding
        if encoding == "off":
            return event
        if (
            encoding == "auto"
            and not force
            and self._queue.qsize() < self._config.queue_compact_after
        ):
            return event
        try:
            raw = _json.dumps_bytes(event)
            if not force and len(raw) < self._config.queue_compact_min_bytes:
                return event
            compressor = zlib.compressobj(6 if force else 1, zlib.DEFLATED, -15)
            packed = b"\x01" + compressor.compress(raw) + compressor.flush()
            if len(packed) >= len(raw):
                return event
            with self._lock:
                self._queue_encoded += 1
                self._queue_raw_bytes += len(raw)
                self._queue_compact_bytes += len(packed)
            return packed
        except Exception:
            return event

    def _decode_queue_payload(self, payload: Any) -> dict[str, Any]:
        if isinstance(payload, dict):
            return payload
        if not isinstance(payload, (bytes, bytearray)) or not payload:
            raise ValueError("queue payload is not an event")
        raw = bytes(payload)
        if raw[0] == 1:
            raw = zlib.decompress(raw[1:], -15)
        elif raw[0] == 0:
            raw = raw[1:]
        event = _json.loads(raw)
        if not isinstance(event, dict):
            raise ValueError("queue payload is not an object")
        with self._lock:
            self._queue_decoded += 1
        return event

    def _enqueue(
        self,
        item: tuple[int, int, dict[str, Any] | bytes],
        timeout: float,
    ) -> bool:
        if timeout <= 0 and self._queue.full():
            return False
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
            _, sequence, _ = self._queue.get_nowait()
        except queue.Empty:
            return
        self._forget_enqueue_time(sequence)
        self._queue.task_done()
        with self._lock:
            self._never_attempted += 1
        self._record_drop("queue_overflow_dropped_oldest")

    def _spool_event(self, event: dict[str, Any]) -> bool:
        if self._spool is None:
            return False
        prepared = self._finalize_one(event)
        if prepared is None:
            return False
        try:
            self._spool.enqueue(prepared)
        except Exception:
            return False
        with self._lock:
            self._spooled += 1
        if self._idle.is_set():
            self._idle.clear()
        return True

    def _preserve_events(self, events: list[dict[str, Any]], reason: str) -> bool:
        if not events:
            return True
        if self._spool is None:
            self._record_drop(reason, len(events))
            return False
        preserved = 0
        direct = 0
        failed = 0
        handoff = self._spool_handoff
        for event in events:
            prepared = self._finalize_one(event)
            if prepared is None:
                failed += 1
                self._record_drop(reason, 1)
                continue
            event = prepared
            if handoff is not None:
                try:
                    handoff.put_nowait(event)
                except queue.Full:
                    pass
                else:
                    preserved += 1
                    continue
            try:
                self._spool.enqueue(event)
            except Exception:
                break
            preserved += 1
            direct += 1
        if direct:
            with self._lock:
                self._spooled += direct
        if preserved and self._idle.is_set():
            self._idle.clear()
        if preserved + failed < len(events):
            self._record_drop("spool_overflow", len(events) - preserved - failed)
            return False
        return failed == 0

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
            self.close(timeout=5.0)

    def flush(self, timeout: Optional[float] = None) -> bool:
        return bool(self.flush_report(timeout)["ok"])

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
            snapshot = self.stats()
            queued = snapshot["queued"]
            remaining = snapshot["pending"]
            flushed = remaining == 0
            timed_out = deadline is not None and not flushed and time.monotonic() >= deadline
            result = self._flush_result(flushed, remaining, queued, timed_out)
            result["spool_events"] = snapshot["spool_events"]
            result["active"] = snapshot["active"]
        with self._lock:
            drop_reasons = dict(self._drop_reasons)
        if self._config.client_reports:
            self._send_client_report()
        stats = self.stats()
        result["delivered"] = stats["sent"]
        result["rejected"] = stats["rejected"]
        result["queued"] = stats["queued"]
        result["in_flight"] = stats["in_flight"]
        result["pending"] = stats["pending"]
        result["dropped"] = stats["dropped"]
        result["drop_reasons"] = drop_reasons
        result["batches"] = stats["batches"]
        result["full_batches"] = stats["full_batches"]
        result["partial_batches"] = stats["partial_batches"]
        result["partial_batch_reasons"] = stats["partial_batch_reasons"]
        result["batch_fill_ratio"] = stats["batch_fill_ratio"]
        result["concurrency_limit"] = stats["concurrency_limit"]
        result["accounted"] = stats["accounted"]
        result["unaccounted"] = stats["unaccounted"]
        result["balanced"] = stats["balanced"]
        result["send_balanced"] = stats["send_balanced"]
        result["memory"] = stats["memory"]
        self._apply_durability(result, stats)
        result["flushed"] = result["pending"] == 0
        result["timed_out"] = (
            deadline is not None and not result["flushed"] and time.monotonic() >= deadline
        )
        result["elapsed"] = round(time.monotonic() - started, 4)
        result["ok"] = result["flushed"] and not result["timed_out"] and result["lossless"]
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

    def _apply_durability(
        self,
        result: dict[str, Any],
        stats: dict[str, Any],
    ) -> None:
        pending = int(stats["pending"])
        spool_events = int(stats["spool_events"])
        spool_corrupt = int(stats.get("spool_corrupt", 0))
        durable_events = min(pending, spool_events) if self._spool_explicit else 0
        result["durable"] = pending == 0 or durable_events >= pending
        result["memory_only"] = max(0, pending - durable_events)
        result["spool_corrupt"] = spool_corrupt
        result["unrecoverable"] = spool_corrupt
        result["lossless"] = (
            stats["dropped"] == 0
            and stats["rejected"] == 0
            and result["memory_only"] == 0
            and spool_corrupt == 0
        )

    def _flush_at_exit_report(self, deadline: Optional[float]) -> dict[str, Any]:
        while deadline is None or time.monotonic() < deadline:
            with self._lock:
                if not self._at_exit:
                    break
                raw_batch = self._at_exit[: self._config.batch_size]
            batch = []
            for item in raw_batch:
                try:
                    batch.append(self._decode_queue_payload(item))
                except Exception:
                    self._record_drop("queue_decode")
            if batch:
                self._deliver_batch(batch)
            with self._lock:
                del self._at_exit[: len(raw_batch)]
        while self._spool_pending() and (deadline is None or time.monotonic() < deadline):
            if not self._drain_spool():
                break
        with self._lock:
            queued = len(self._at_exit)
        spool_events = self._spool_stats()["events"]
        remaining = queued + spool_events
        timed_out = deadline is not None and remaining > 0 and time.monotonic() >= deadline
        result = self._flush_result(remaining == 0, remaining, queued, timed_out)
        result["spool_events"] = spool_events
        result["active"] = 0
        return result

    def _spool_stats(self) -> dict[str, int]:
        if self._spool is None:
            return {"events": 0, "bytes": 0, "corrupt": 0}
        try:
            stats = self._spool.stats()
        except Exception:
            return {"events": 0, "bytes": 0, "corrupt": 0}
        return {
            "events": int(stats["events"]),
            "bytes": int(stats["bytes"]),
            "corrupt": int(stats.get("corrupt", 0)),
        }

    def _drain_handoff_to_spool(self, deadline: Optional[float]) -> int:
        handoff = self._spool_handoff
        if handoff is None:
            return 0
        unsaved = 0
        while True:
            try:
                event = self._decode_queue_payload(handoff.get_nowait())
            except queue.Empty:
                break
            except Exception:
                handoff.task_done()
                unsaved += 1
                continue
            prepared = self._finalize_one(event)
            if prepared is None:
                handoff.task_done()
                unsaved += 1
                continue
            event = prepared
            try:
                if (
                    self._spool is not None
                    and self._spool_explicit
                    and (deadline is None or time.monotonic() < deadline)
                ):
                    self._spool.enqueue(event)
                    with self._lock:
                        self._spooled += 1
                else:
                    unsaved += 1
            except Exception:
                unsaved += 1
            finally:
                handoff.task_done()
        return unsaved

    def _drain_pending_to_spool(self, deadline: Optional[float]) -> int:
        unsaved = 0
        while True:
            try:
                _, sequence, payload = self._queue.get_nowait()
            except queue.Empty:
                break
            self._forget_enqueue_time(sequence)
            self._queue.task_done()
            try:
                prepared = self._finalize_one(self._decode_queue_payload(payload))
                if prepared is None:
                    raise ValueError("finalize failed")
                event = prepared
                if (
                    self._spool is not None
                    and self._spool_explicit
                    and (deadline is None or time.monotonic() < deadline)
                ):
                    self._spool.enqueue(event)
                    with self._lock:
                        self._spooled += 1
                else:
                    unsaved += 1
            except Exception:
                unsaved += 1
        with self._lock:
            at_exit = list(self._at_exit)
            self._at_exit.clear()
        for item in at_exit:
            try:
                prepared = self._finalize_one(self._decode_queue_payload(item))
                if prepared is None:
                    raise ValueError("finalize failed")
                event = prepared
                if (
                    self._spool is not None
                    and self._spool_explicit
                    and (deadline is None or time.monotonic() < deadline)
                ):
                    self._spool.enqueue(event)
                    with self._lock:
                        self._spooled += 1
                else:
                    unsaved += 1
            except Exception:
                unsaved += 1
        return unsaved

    def close(self, timeout: Optional[float] = 5.0) -> dict[str, Any]:
        started = time.monotonic()
        deadline = None if timeout is None else started + max(0.0, timeout)
        flush_timeout = None if timeout is None else max(0.0, timeout) / 2.0
        result = self.flush_report(flush_timeout)
        if self._config.mode == "thread":
            self._stop.set()
            for thread in self._threads:
                join_timeout = None if deadline is None else max(0.0, deadline - time.monotonic())
                thread.join(join_timeout)
            alive = [thread for thread in self._threads if thread.is_alive()]
            if alive:
                stats = self.stats()
                result["shutdown_incomplete"] = True
                result["shutdown_remaining"] = stats["pending"]
                result["spool_preserved"] = 0
                result["durable"] = False
                result["memory_only"] = stats["pending"]
                result["lossless"] = False
                result["stopped"] = False
                return result
            self._threads.clear()
        else:
            self._stop.set()

        pending_before = self.stats()["pending"]
        writer_stopped = self._stop_spool_writer(deadline)
        if writer_stopped:
            unsaved = self._drain_handoff_to_spool(deadline)
        else:
            handoff = self._spool_handoff
            unsaved = handoff.qsize() if handoff is not None else 0
        unsaved += self._drain_pending_to_spool(deadline)

        if not self._spool_explicit:
            unsaved = pending_before
        preserved = max(0, pending_before - unsaved) if self._spool_explicit else 0
        if unsaved:
            self._record_drop("shutdown_drop", unsaved)
        if self._spool is not None and not self._spool_explicit:
            with contextlib.suppress(Exception):
                self._spool.purge()
        if unsaved and self._config.client_reports:
            self._send_client_report()
        self._idle.set()
        stats = self.stats()
        result["shutdown_remaining"] = pending_before
        result["spool_preserved"] = preserved
        result["dropped"] = stats["dropped"]
        result["rejected"] = stats["rejected"]
        result["pending"] = stats["pending"]
        result["spool_events"] = stats["spool_events"]
        result["spool_corrupt"] = stats["spool_corrupt"]
        result["unrecoverable"] = stats["unrecoverable"]
        result["durable"] = unsaved == 0 and (stats["pending"] == 0 or self._spool_explicit)
        result["memory_only"] = unsaved
        result["lossless"] = (
            stats["dropped"] == 0
            and stats["rejected"] == 0
            and unsaved == 0
            and stats["spool_corrupt"] == 0
        )
        result["stopped"] = True
        self._close_connections()
        if self._spool is not None:
            with contextlib.suppress(Exception):
                self._spool.close()
        return result

    def after_fork(self) -> None:
        self._lock = threading.Lock()
        self._batch_lock = threading.Lock()
        self._adaptive_mode = "batch"
        self._adaptive_candidate = self._adaptive_mode
        self._adaptive_streak = 0
        self._adaptive_switches = 0
        self._last_batch_limit = self._config.batch_size
        self._last_batch_window = self._config.batch_window
        self._connections = threading.local()
        self._connection_registry = []
        self._connection_registry_lock = threading.Lock()
        self._connections_opened = 0
        self._connection_reuses = 0
        self._finalize_lock = threading.Lock()
        self._spool_lock = threading.Lock()
        self._spool_handoff = None
        self._spool_recovered = 0
        self._spool_stop = threading.Event()
        self._spool_thread = None
        self._spool_handoff_dropped = 0
        self._queue = queue.PriorityQueue(maxsize=self._config.max_queue)
        self._sequence = itertools.count(1)
        self._stop = threading.Event()
        self._idle = threading.Event()
        self._idle.set()
        self._active = 0
        self._threads = []
        self._at_exit = []
        self._generated = 0
        self._admitted = 0
        self._sent = 0
        self._failed = 0
        self._dropped = 0
        self._purged = 0
        self._retries = 0
        self._retry_tokens = float(self._config.retry_budget_min)
        self._retry_tokens_max = max(self._config.retry_budget_min, 1000)
        self._concurrency_limit = max(1, self._config.workers)
        self._concurrency_successes = 0
        self._concurrency_cv = threading.Condition()
        self._inflight_deliveries = 0
        self._spooled = 0
        self._spool_in_flight = 0
        self._failures = 0
        self._attempted = 0
        self._invariant_warned = False
        self._rejected = 0
        self._filtered = 0
        self._never_attempted = 0
        self._http_attempts = 0
        self._http_initial = 0
        self._http_retries = 0
        self._http_accepted = 0
        self._server_events = 0
        self._http_bytes = 0
        self._serialized = 0
        self._batches = 0
        self._batch_events = 0
        self._full_batches = 0
        self._partial_batches = 0
        self._partial_batch_reasons = {}
        self._queue_admitted = 0
        self._queue_rejected = 0
        self._duplicates = 0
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
            1 if self._config.wire_version == "auto" else int(self._config.wire_version)
        )
        self._envelope_supported = None
        self._compression_supported = None
        self._spool = None
        self._spool_retry_after = 0.0
        self._open_spool()
        if self._config.mode == "thread":
            self._start_spool_writer()
            self._start_workers()

    def stats(self) -> dict[str, Any]:
        spool = self._spool_stats()
        with self._lock:
            queue_depth = self._queue.qsize()
            at_exit = len(self._at_exit)
            handoff_depth = self._spool_handoff.qsize() if self._spool_handoff is not None else 0
            spool_events = max(0, spool["events"] - self._spool_in_flight)
            queued = queue_depth + at_exit + handoff_depth + spool_events
            in_flight = self._active
            pending = queued + in_flight
            queue_wait_samples = (
                list(self._queue_wait_samples) if self._queue_wait_samples is not None else None
            )
            with self._queue.mutex:
                queued_payloads = [item[2] for item in self._queue.queue]
            queue_bytes = sum(_payload_size(payload) for payload in queued_payloads)
            corrupt = spool["corrupt"]
            total = self._generated + self._spool_recovered + corrupt
            accounted = (
                self._sent + self._dropped + self._rejected + self._filtered + pending + corrupt
            )
            unaccounted = total - accounted
            result = {
                "generated": self._generated,
                "spool_recovered": self._spool_recovered,
                "total": total,
                "delivered": self._sent,
                "sent": self._sent,
                "failed": self._failed,
                "dropped": self._dropped,
                "purged": self._purged,
                "retries": self._retries,
                "retry_budget": round(self._retry_tokens, 3),
                "concurrency_limit": self._concurrency_limit,
                "queued": queued,
                "queue_depth": queue_depth,
                "queue_bytes": queue_bytes,
                "memory": {
                    "queue_bytes": queue_bytes,
                    "spool_bytes": spool["bytes"],
                    "spool_events": spool_events,
                    "spool_corrupt": corrupt,
                    "at_exit": at_exit,
                },
                "at_exit": at_exit,
                "active": self._active,
                "in_flight": in_flight,
                "spooled": self._spooled,
                "spool_events": spool_events,
                "spool_in_flight": self._spool_in_flight,
                "spool_bytes": spool["bytes"],
                "spool_corrupt": corrupt,
                "unrecoverable": corrupt,
                "spool_handoff": handoff_depth,
                "spool_handoff_dropped": self._spool_handoff_dropped,
                "remaining": pending,
                "pending": pending,
                "accounted": accounted,
                "unaccounted": unaccounted,
                "balanced": unaccounted == 0,
                "attempted": self._attempted,
                "rejected": self._rejected,
                "filtered": self._filtered,
                "never_attempted": self._never_attempted,
                "http_attempts": self._http_attempts,
                "initial_http_requests": self._http_initial,
                "retry_http_requests": self._http_retries,
                "http_accepted": self._http_accepted,
                "server_accepted_events": self._server_events,
                "http_bytes": self._http_bytes,
                "events_per_request": (
                    round(self._sent / self._http_attempts, 2) if self._http_attempts else 0.0
                ),
                "batches": self._batches,
                "batch_events": self._batch_events,
                "full_batches": self._full_batches,
                "partial_batches": self._partial_batches,
                "partial_batch_reasons": dict(self._partial_batch_reasons),
                "avg_batch_size": (
                    round(self._batch_events / self._batches, 2) if self._batches else 0.0
                ),
                "batch_fill_ratio": (
                    round(self._batch_events / self._batches / self._config.batch_size, 4)
                    if self._batches
                    else 0.0
                ),
                "partial_flush_reasons": dict(self._partial_batch_reasons),
                "serialized": self._serialized,
                "queue_admitted": self._queue_admitted,
                "queue_rejected": self._queue_rejected,
                "admitted": self._admitted,
                "send_attempted": self._generated,
                "send_rejected": self._queue_rejected,
                "send_balanced": (self._generated == self._admitted + self._queue_rejected),
                "persisted": self._spooled,
                "duplicates": self._duplicates,
                "queue_wait_count": self._queue_wait_count,
                "queue_wait_avg_ms": (
                    round(self._queue_wait_total / self._queue_wait_count, 4)
                    if self._queue_wait_count
                    else 0.0
                ),
                "queue_wait_max_ms": round(self._queue_wait_max, 4),
                "active_events": self._active,
                "inflight_deliveries": self._inflight_deliveries,
                "last_status": self._last_status,
                "last_error": self._last_error,
                "last_retry_after": self._last_retry_after,
                "drop_reasons": dict(self._drop_reasons),
                "client_reports_sent": self._client_reports_sent,
                "client_reports_failed": self._client_reports_failed,
                "last_flush": dict(self._last_flush),
                "workers": self._config.workers,
                "batch_size": self._config.batch_size,
                "adaptive_batching": self._config.adaptive_batching,
                "batch_mode": self._adaptive_mode,
                "adaptive_switches": self._adaptive_switches,
                "last_batch_limit": self._last_batch_limit,
                "last_batch_window": self._last_batch_window,
                "reuse_connections": self._config.reuse_connections,
                "connections_opened": self._connections_opened,
                "connection_reuses": self._connection_reuses,
                "wire_format": self._config.wire_format,
                "wire_version": self._wire_version,
                "rate_limited": self._rate_limited,
                "rate_limited_for": max(0.0, round(self._rate_limited_until - time.monotonic(), 3)),
                "rate_limit_reason": self._rate_limit_reason,
                "queue_policy": self._config.queue_policy,
                "queue_encoding": self._config.queue_encoding,
                "queue_encoded": self._queue_encoded,
                "queue_decoded": self._queue_decoded,
                "queue_raw_bytes": self._queue_raw_bytes,
                "queue_compact_bytes": self._queue_compact_bytes,
                "queue_compression_ratio": (
                    round(self._queue_raw_bytes / self._queue_compact_bytes, 2)
                    if self._queue_compact_bytes
                    else 1.0
                ),
                "queue_wait_sample_limit": self._config.queue_wait_sample_limit,
                "breaker_opens": self._breaker_opens,
                "breaker_state": (
                    "open"
                    if self._open_until > time.monotonic()
                    else "half_open"
                    if self._open_until
                    else "closed"
                ),
            }
        result["queue_wait_p50_ms"] = _percentile_ms(queue_wait_samples, 0.50)
        result["queue_wait_p95_ms"] = _percentile_ms(queue_wait_samples, 0.95)
        result["queue_wait_p99_ms"] = _percentile_ms(queue_wait_samples, 0.99)
        result["queue_wait_p999_ms"] = _percentile_ms(queue_wait_samples, 0.999)
        if result["breaker_state"] == "open" or result["rate_limited"]:
            result["health"] = "failing"
            result["health_reason"] = (
                "circuit_open"
                if result["breaker_state"] == "open"
                else result["rate_limit_reason"] or "rate_limited"
            )
        elif (
            result["dropped"]
            or result["spool_events"]
            or result["spool_corrupt"]
            or result["failed"]
            or result["queue_rejected"]
        ):
            result["health"] = "degraded"
            result["health_reason"] = "delivery_issues"
        else:
            result["health"] = "healthy"
            result["health_reason"] = ""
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
            self._enqueue_times.clear()
            self._purged += purged
            if self._queue.unfinished_tasks == 0 and self._active == 0:
                self._idle.set()
        if self._spool is not None:
            purged += self._spool.purge()
        if purged:
            self._record_drop("purged", purged)
        return purged

    def _record_batch(self, size: int, reason: str) -> None:
        with self._lock:
            self._batches += 1
            self._batch_events += size
            if size >= self._config.batch_size:
                self._full_batches += 1
            else:
                self._partial_batches += 1
                self._partial_batch_reasons[reason] = self._partial_batch_reasons.get(reason, 0) + 1

    def _adaptive_batch_parameters(self) -> tuple[int, float]:
        if not self._config.adaptive_batching:
            return self._config.batch_size, self._config.batch_window
        candidate = (
            "immediate" if self._queue.qsize() <= self._config.adaptive_immediate_depth else "batch"
        )
        if candidate == self._adaptive_mode:
            self._adaptive_streak = 0
        else:
            self._adaptive_streak += 1
            if self._adaptive_streak >= self._config.adaptive_hysteresis:
                self._adaptive_mode = candidate
                self._adaptive_candidate = candidate
                self._adaptive_streak = 0
                self._adaptive_switches += 1
        if self._adaptive_mode == "immediate":
            return 1, 0.0
        return self._config.batch_size, self._config.batch_window

    def _collect_batch(self) -> Optional[tuple[list[dict[str, Any]], bool]]:
        limit, window = self._adaptive_batch_parameters()
        self._last_batch_limit = limit
        self._last_batch_window = window
        try:
            _, sequence, payload = self._queue.get(timeout=0.1)
            self._record_queue_wait(sequence)
        except queue.Empty:
            if self._drain_spool():
                return None
            self._maybe_idle()
            return None
        try:
            event = self._decode_queue_payload(payload)
        except Exception:
            self._queue.task_done()
            self._record_drop("queue_decode")
            self._maybe_idle()
            return None
        with self._lock:
            self._active += 1
        if event.get("__stop__"):
            self._queue.task_done()
            with self._lock:
                self._active -= 1
            return [], True
        batch = [event]
        stopped = False
        deadline = time.monotonic() + window if window > 0 else 0.0
        while len(batch) < limit and not self._rate_limit_active() and not self._breaker_open():
            try:
                if deadline:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    _, following_sequence, following_payload = self._queue.get(timeout=remaining)
                    self._record_queue_wait(following_sequence)
                else:
                    _, following_sequence, following_payload = self._queue.get_nowait()
                    self._record_queue_wait(following_sequence)
            except queue.Empty:
                break
            try:
                following = self._decode_queue_payload(following_payload)
            except Exception:
                self._queue.task_done()
                self._record_drop("queue_decode")
                continue
            if following.get("__stop__"):
                self._queue.task_done()
                stopped = True
                break
            batch.append(following)
            with self._lock:
                self._active += 1
        reason = (
            "full"
            if len(batch) >= limit and limit == self._config.batch_size
            else "shutdown"
            if stopped
            else "rate_limited"
            if self._rate_limit_active() or self._breaker_open()
            else "immediate"
            if limit == 1
            else "window"
            if window > 0
            else "queue_empty"
        )
        self._record_batch(len(batch), reason)
        return batch, stopped

    def _worker(self) -> None:
        while not self._stop.is_set():
            if self._rate_limit_active() or self._breaker_open():
                self._stop.wait(0.05)
                continue
            if not self._batch_lock.acquire(timeout=0.1):
                continue
            try:
                collected = self._collect_batch()
            finally:
                self._batch_lock.release()
            if collected is None:
                continue
            batch, stopped = collected
            if stopped:
                return
            self._acquire_delivery_slot()
            try:
                ok = self._deliver_batch(batch)[0]
                self._adjust_concurrency(ok)
            finally:
                self._release_delivery_slot()
                for _ in batch:
                    self._queue.task_done()
                with self._lock:
                    self._active -= len(batch)
                self._maybe_idle()

    def _acquire_delivery_slot(self) -> None:
        if not self._config.adaptive_concurrency:
            return
        with self._concurrency_cv:
            while self._inflight_deliveries >= self._concurrency_limit:
                self._concurrency_cv.wait(0.1)
            self._inflight_deliveries += 1

    def _release_delivery_slot(self) -> None:
        if not self._config.adaptive_concurrency:
            return
        with self._concurrency_cv:
            self._inflight_deliveries = max(0, self._inflight_deliveries - 1)
            self._concurrency_cv.notify()

    def _adjust_concurrency(self, ok: bool) -> None:
        if not self._config.adaptive_concurrency:
            return
        with self._concurrency_cv:
            if ok:
                self._concurrency_successes += 1
                if (
                    self._concurrency_successes >= 20
                    and self._concurrency_limit < self._config.workers
                ):
                    self._concurrency_limit += 1
                    self._concurrency_successes = 0
                    self._concurrency_cv.notify()
            else:
                self._concurrency_successes = 0
                self._concurrency_limit = max(1, self._concurrency_limit // 2)
                self._concurrency_cv.notify()

    def _drain_spool(self) -> bool:
        if self._spool is None:
            return False
        if self._rate_limit_active() or self._breaker_open():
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
                self._maybe_idle()
                return False
            self._record_batch(len(items), "spool")
            with self._lock:
                self._active += len(items)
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
                    self._active -= len(items)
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

    def _forget_enqueue_time(self, sequence: int) -> None:
        if not self._config.collect_queue_wait:
            return
        with self._lock:
            self._enqueue_times.pop(sequence, None)

    def _record_queue_wait(self, sequence: int) -> None:
        if not self._config.collect_queue_wait:
            return
        now = time.monotonic()
        with self._lock:
            started = self._enqueue_times.pop(sequence, None)
            if started is None:
                return
            wait_ms = (now - started) * 1000.0
            self._queue_wait_total += wait_ms
            self._queue_wait_count += 1
            if wait_ms > self._queue_wait_max:
                self._queue_wait_max = wait_ms
            if (
                self._queue_wait_samples is not None
                and len(self._queue_wait_samples) < self._config.queue_wait_sample_limit
            ):
                self._queue_wait_samples.append(wait_ms)

    def _maybe_idle(self) -> None:
        handoff = self._spool_handoff
        if handoff is not None and handoff.unfinished_tasks:
            return
        with self._lock:
            if (
                self._queue.unfinished_tasks == 0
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

    def _finalize_one(self, event: dict[str, Any]) -> Optional[dict[str, Any]]:
        if event.get(_FINALIZED_KEY):
            return event
        if self._finalize is None:
            return event
        try:
            result = self._finalize(event)
        except Exception:
            return None
        if not isinstance(result, dict) or result.get("_dropped"):
            return None
        result = dict(result)
        result[_FINALIZED_KEY] = True
        return result

    def _finalize_batch(
        self,
        events: list[dict[str, Any]],
    ) -> tuple[list[dict[str, Any]], list[int], list[int]]:
        if self._finalize is None:
            return events, list(range(len(events))), []
        finalized: list[dict[str, Any]] = []
        positions: list[int] = []
        dropped: list[int] = []
        with self._finalize_lock:
            for index, event in enumerate(events):
                result = self._finalize_one(event)
                if result is None:
                    event["_dropped"] = True
                    dropped.append(index)
                else:
                    finalized.append(result)
                    positions.append(index)
        return finalized, positions, dropped

    def _deliver_batch(
        self,
        events: list[dict[str, Any]],
        *,
        record_failure: bool = True,
    ) -> tuple[bool, bool, list[bool]]:
        if not events:
            return True, False, []
        if self._rate_limit_active() or self._breaker_open():
            with self._lock:
                self._rate_limited += len(events)
                self._never_attempted += len(events)
            if record_failure:
                self._preserve_events(events, "backpressure")
            return False, False, [False] * len(events)
        finalized, positions, dropped = self._finalize_batch(events)
        if dropped:
            with self._lock:
                self._filtered += len(dropped)
        if not finalized:
            return True, False, [True] * len(events)
        with self._lock:
            self._attempted += len(finalized)
            self._serialized += len(finalized)
        ok, permanent, results = self._send_batch(finalized)
        sent = sum(1 for result in results if result)
        failed = len(finalized) - sent
        retryable_failed: list[dict[str, Any]] = []
        self._refill_retry_budget(sent)
        with self._lock:
            self._sent += sent
            if failed:
                self._failed += failed
                if permanent:
                    self._rejected += failed
                else:
                    retryable_failed = [
                        event for event, delivered in zip(finalized, results) if not delivered
                    ]
                    self._failures += 1
                    if self._failures >= self._config.breaker_threshold:
                        self._open_until = time.monotonic() + self._config.breaker_reset
                        self._breaker_opens += 1
            else:
                self._failures = 0
                self._open_until = 0.0
        if retryable_failed and record_failure:
            self._preserve_events(retryable_failed, "send_failed")
        merged = [True] * len(events)
        for position, delivered in zip(positions, results):
            merged[position] = delivered
        return ok, permanent, merged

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

    def _send_batch(self, events: list[dict[str, Any]]) -> tuple[bool, bool, list[bool]]:
        if not events:
            return True, False, []
        if self._config.wire_format == "event" or (
            len(events) == 1 and self._config.wire_format != "envelope"
        ):
            return self._send_individual(events)
        if self._envelope_supported is False:
            return self._send_individual(events)
        prepared = [_prepare_event(event) for event in events]
        if len(events) > 1 and sum(len(item.body) for item in prepared) > self._config.batch_bytes:
            midpoint = max(1, len(events) // 2)
            first = self._send_batch(events[:midpoint])
            second = self._send_batch(events[midpoint:])
            return (
                first[0] and second[0],
                first[1] and second[1],
                first[2] + second[2],
            )
        ok, permanent, status = self._send_envelope_with_retry(events, prepared)
        if ok:
            return True, False, [True] * len(events)
        if self._config.wire_format == "envelope":
            return False, permanent, [False] * len(events)
        if self._config.wire_format == "auto" and status in _ENVELOPE_FALLBACK:
            self._envelope_supported = False
            return self._send_individual(events)
        if status == 0 or _retryable_status(status):
            return False, False, [False] * len(events)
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
            ok, retry_after, retryable = self._post(event, retry=attempt > 0)
            if ok:
                return True, False
            if not retryable:
                return False, True
            if attempt + 1 >= attempts:
                return False, False
            if retry_after is not None and retry_after > 5.0:
                return False, False
            if not self._backoff(attempt, retry_after):
                return False, False
        return False, False

    def _send_envelope_with_retry(
        self,
        events: list[dict[str, Any]],
        prepared: Optional[list[_PreparedEvent]] = None,
    ) -> tuple[bool, bool, int]:
        attempts = max(0, self._config.max_retries) + 1
        for attempt in range(attempts):
            if self._rate_limit_active():
                return False, False, 0
            ok, retry_after, retryable, status = self._post_envelope(
                events,
                retry=attempt > 0,
                prepared=prepared,
            )
            if ok:
                return True, False, status
            if not retryable:
                return False, True, status
            if attempt + 1 >= attempts:
                return False, False, status
            if retry_after is not None and retry_after > 5.0:
                return False, False, status
            if not self._backoff(attempt, retry_after):
                return False, False, status
        return False, False, 0

    def _backoff(self, attempt: int, retry_after: Optional[float]) -> bool:
        with self._lock:
            if self._retry_tokens < 1.0:
                return False
            self._retry_tokens -= 1.0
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
        return True

    def _refill_retry_budget(self, sent: int) -> None:
        if sent <= 0 or self._config.retry_budget <= 0:
            return
        with self._lock:
            self._retry_tokens = min(
                self._retry_tokens_max,
                self._retry_tokens + sent * self._config.retry_budget,
            )

    def _post(
        self,
        event: dict[str, Any],
        *,
        retry: bool = False,
    ) -> tuple[bool, Optional[float], bool]:
        try:
            payload = _json.dumps(_wire_event(event), separators=(",", ":")).encode("utf-8")
        except Exception:
            return False, None, False
        return self._post_bytes(
            payload,
            content_type="application/json",
            event_id=event.get("event_id"),
            batch_size=1,
            compressed=False,
            retry=retry,
        )[:3]

    def _post_envelope(
        self,
        events: list[dict[str, Any]],
        *,
        retry: bool = False,
        prepared: Optional[list[_PreparedEvent]] = None,
    ) -> tuple[bool, Optional[float], bool, int]:
        payload = _encode_envelope(events, prepared)
        compressed = bool(self._config.compress) and self._compression_supported is not False
        result = self._post_bytes(
            payload,
            content_type=self._config.envelope_type,
            event_id=events[0].get("event_id") if events else None,
            batch_size=len(events),
            compressed=compressed,
            retry=retry,
        )
        if not result[0] and compressed and result[3] in {400, 415}:
            self._compression_supported = False
            result = self._post_bytes(
                payload,
                content_type=self._config.envelope_type,
                event_id=events[0].get("event_id") if events else None,
                batch_size=len(events),
                compressed=False,
                retry=True,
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
        retry: bool = False,
    ) -> tuple[bool, Optional[float], bool, int]:
        headers = {
            "Accept": (
                content_type if content_type == self._config.envelope_type else "application/json"
            ),
            "Content-Type": content_type,
            "User-Agent": f"strelton-python/{__version__}",
            "X-Strelton-Wire": str(self._wire_version),
            "X-Strelton-Wire-Supported": "1,2",
            "X-Strelton-Batch-Size": str(batch_size),
        }
        if event_id:
            headers["X-Strelton-Event-Id"] = str(event_id)
        if self._config.key:
            headers["X-Strelton-Key"] = self._config.key
        if compressed:
            payload = gzip.compress(payload)
            headers["Content-Encoding"] = "gzip"
        headers.update(self._config.headers)
        result = self._request(
            self._endpoint,
            payload,
            headers,
            batch_size=batch_size,
            retry=retry,
        )
        if not result[0] and result[3] in {404, 405} and self._endpoint.endswith("/envelope/"):
            self._endpoint = self._endpoint[:-1]
            result = self._request(
                self._endpoint,
                payload,
                headers,
                batch_size=batch_size,
                retry=True,
            )
        return result

    def _request(
        self,
        endpoint: str,
        payload: bytes,
        headers: dict[str, str],
        *,
        batch_size: int = 1,
        retry: bool = False,
    ) -> tuple[bool, Optional[float], bool, int]:
        if self._config.reuse_connections and not _proxy_configured():
            return self._request_reused(
                endpoint,
                payload,
                headers,
                batch_size=batch_size,
                retry=retry,
            )
        return self._request_urllib(
            endpoint,
            payload,
            headers,
            batch_size=batch_size,
            retry=retry,
        )

    def _request_reused(
        self,
        endpoint: str,
        payload: bytes,
        headers: dict[str, str],
        *,
        batch_size: int = 1,
        retry: bool = False,
    ) -> tuple[bool, Optional[float], bool, int]:
        with self._lock:
            self._http_attempts += 1
            if retry:
                self._http_retries += 1
            else:
                self._http_initial += 1
            self._http_bytes += len(payload)
        last_error: Optional[BaseException] = None
        for attempt in range(2):
            connection, path = self._persistent_connection(endpoint)
            try:
                with _suppress_http_requests():
                    connection.request("POST", path, body=payload, headers=headers)
                    response = connection.getresponse()
                    response.read()
                status = int(response.status)
                will_close = bool(response.will_close)
                response_headers = response.headers
                break
            except (http.client.HTTPException, OSError) as exc:
                last_error = exc
                self._close_connection()
                if attempt == 0:
                    continue
                with self._lock:
                    self._last_status = None
                    self._last_error = type(exc).__name__
                    self._last_retry_after = None
                return False, None, True, 0
        else:
            with self._lock:
                self._last_status = None
                self._last_error = type(last_error).__name__ if last_error else "unknown"
                self._last_retry_after = None
            return False, None, True, 0
        if will_close:
            self._close_connection()
        self._negotiate_wire(response_headers.get("X-Strelton-Wire"))
        accepted = 200 <= status < 300
        if accepted:
            with self._lock:
                self._http_accepted += 1
                self._server_events += max(0, batch_size)
                self._last_status = status
                self._last_error = ""
                self._last_retry_after = None
            return True, None, False, status
        retry_after = _retry_after(response_headers.get("Retry-After"))
        header = None
        for name, value in response_headers.items():
            if name.lower().endswith("rate-limits"):
                header = value
                break
        header_seconds = _rate_limit_seconds(header)
        if status == 429 or header_seconds is not None:
            seconds = max(retry_after or 0.0, header_seconds or 0.0)
            if seconds > 0:
                self._apply_rate_limit(seconds, f"http_{status}")
        with self._lock:
            self._last_status = status
            self._last_error = f"http_{status}"
            self._last_retry_after = retry_after
        return False, retry_after, _retryable_status(status), status

    def _persistent_connection(self, endpoint: str) -> tuple[http.client.HTTPConnection, str]:
        parsed = urllib.parse.urlsplit(endpoint)
        scheme = parsed.scheme.lower()
        host = parsed.hostname or ""
        if scheme not in {"http", "https"} or not host:
            raise ValueError("unsupported endpoint")
        port = parsed.port or (443 if scheme == "https" else 80)
        key = (scheme, host, port)
        path = parsed.path or "/"
        if parsed.query:
            path = f"{path}?{parsed.query}"
        connection = getattr(self._connections, "connection", None)
        if connection is not None and getattr(self._connections, "key", None) == key:
            with self._lock:
                self._connection_reuses += 1
            return connection, path
        self._close_connection()
        if scheme == "https":
            connection = http.client.HTTPSConnection(
                host,
                port,
                timeout=self._config.timeout,
                context=ssl.create_default_context(),
            )
        else:
            connection = http.client.HTTPConnection(
                host,
                port,
                timeout=self._config.timeout,
            )
        self._connections.connection = connection
        self._connections.key = key
        with self._connection_registry_lock:
            self._connection_registry.append(connection)
        with self._lock:
            self._connections_opened += 1
        return connection, path

    def _close_connection(self) -> None:
        connection = getattr(self._connections, "connection", None)
        if connection is None:
            return
        with contextlib.suppress(Exception):
            connection.close()
        self._connections.connection = None
        self._connections.key = None
        with self._connection_registry_lock, contextlib.suppress(ValueError):
            self._connection_registry.remove(connection)

    def _close_connections(self) -> None:
        self._close_connection()
        with self._connection_registry_lock:
            connections = list(self._connection_registry)
            self._connection_registry.clear()
        for connection in connections:
            with contextlib.suppress(Exception):
                connection.close()

    def _request_urllib(
        self,
        endpoint: str,
        payload: bytes,
        headers: dict[str, str],
        *,
        batch_size: int = 1,
        retry: bool = False,
    ) -> tuple[bool, Optional[float], bool, int]:
        request = urllib.request.Request(
            endpoint,
            data=payload,
            headers=headers,
            method="POST",
        )
        with self._lock:
            self._http_attempts += 1
            if retry:
                self._http_retries += 1
            else:
                self._http_initial += 1
            self._http_bytes += len(payload)
        try:
            with (
                _suppress_http_requests(),
                urllib.request.urlopen(
                    request,
                    timeout=self._config.timeout,
                ) as response,
            ):
                self._negotiate_wire(response.headers.get("X-Strelton-Wire"))
                status = int(response.status)
                accepted = 200 <= status < 300
                with self._lock:
                    if accepted:
                        self._http_accepted += 1
                        self._server_events += max(0, batch_size)
                    self._last_status = status
                    self._last_error = ""
                    self._last_retry_after = None
                return accepted, None, False, status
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
            content_type=self._config.envelope_type,
            event_id=None,
            batch_size=0,
            compressed=compressed,
        )
        if not result[0] and compressed and result[3] in {400, 415}:
            self._compression_supported = False
            result = self._post_bytes(
                payload,
                content_type=self._config.envelope_type,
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


@dataclass(frozen=True)
class _PreparedEvent:
    item_type: str
    body: bytes
    attachments: tuple[tuple[str, str, bytes], ...]


def _wire_event(event: dict[str, Any]) -> dict[str, Any]:
    if _FINALIZED_KEY not in event:
        return event
    return {key: value for key, value in event.items() if key != _FINALIZED_KEY}


def _prepare_event(event: dict[str, Any]) -> _PreparedEvent:
    item_type = _envelope_item_type(event)
    payload, attachments = _attachment_parts(
        _normalize_envelope_payload(_wire_event(event), item_type)
    )
    return _PreparedEvent(
        item_type,
        _json.dumps_bytes(payload),
        tuple(attachments),
    )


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
    "feedback": "feedback",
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
        content_type = str(attachment.get("content_type") or "application/octet-stream")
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
    duration_value = max(0.0, float(duration)) if isinstance(duration, (int, float)) else 0.0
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


def _normalize_envelope_payload(
    event: dict[str, Any],
    item_type: Optional[str] = None,
) -> dict[str, Any]:
    item_type = item_type or _envelope_item_type(event)
    if item_type == "session":
        return _normalize_session(event)
    if item_type == "check_in":
        return _normalize_check_in(event)
    return event


def _encode_envelope(
    events: list[dict[str, Any]],
    prepared: Optional[list[_PreparedEvent]] = None,
) -> bytes:
    header = {
        "event_id": str(events[0].get("event_id") or uuid.uuid4().hex),
        "sent_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "sdk": {"name": "strelton-python", "version": __version__},
    }
    chunks = [_json.dumps_bytes(header)]
    items = prepared if prepared is not None else [_prepare_event(event) for event in events]
    for item in items:
        item_header = {"type": item.item_type, "length": len(item.body)}
        chunks.append(_json.dumps_bytes(item_header))
        chunks.append(item.body)
        for name, content_type, data in item.attachments:
            attachment_item = {
                "type": "attachment",
                "length": len(data),
                "filename": name,
                "content_type": content_type,
                "attachment_type": "event.attachment",
            }
            chunks.append(_json.dumps_bytes(attachment_item))
            chunks.append(data)
    return b"\n".join(chunks) + b"\n"


def _encode_client_report(reasons: dict[str, int]) -> bytes:
    body = _json.dumps_bytes(
        {
            "timestamp": time.time(),
            "discarded_events": [
                {"reason": reason, "category": "default", "quantity": count}
                for reason, count in sorted(reasons.items())
            ],
        }
    )
    header = {
        "event_id": uuid.uuid4().hex,
        "sent_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "sdk": {"name": "strelton-python", "version": __version__},
    }
    item = {"type": "client_report", "length": len(body)}
    return (
        b"\n".join(
            (
                _json.dumps_bytes(header),
                _json.dumps_bytes(item),
                body,
            )
        )
        + b"\n"
    )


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


def _payload_size(payload: Any) -> int:
    if isinstance(payload, (bytes, bytearray)):
        return len(payload)
    if isinstance(payload, dict):
        message = payload.get("message")
        return sys.getsizeof(payload) + (len(message) if isinstance(message, str) else 0)
    return sys.getsizeof(payload)


def _percentile_ms(values: Optional[list[float]], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round(fraction * (len(ordered) - 1))))
    return round(ordered[index], 4)


def _proxy_configured() -> bool:
    return any(
        os.environ.get(name)
        for name in (
            "HTTP_PROXY",
            "HTTPS_PROXY",
            "ALL_PROXY",
            "http_proxy",
            "https_proxy",
            "all_proxy",
        )
    )


def _retry_after(value: Optional[str]) -> Optional[float]:
    if value is None:
        return None
    try:
        seconds = float(value)
    except ValueError:
        return None
    return max(0.0, min(seconds, 3600.0))


__all__ = ["Priority", "Transport", "TransportConfig"]
