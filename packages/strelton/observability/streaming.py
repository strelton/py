from __future__ import annotations

import time
from collections.abc import AsyncIterator, Iterator
from types import TracebackType
from typing import Any, Callable, Optional

from .tracing import start_span


class StreamTracker:
    def __init__(
        self,
        name: str,
        *,
        kind: str = "stream",
        handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    ) -> None:
        self.name = str(name)
        self.kind = str(kind)
        self.handler = handler
        self.chunks = 0
        self.bytes = 0
        self.first_chunk_ms: Optional[float] = None
        self.status = "ok"
        self._started = time.perf_counter()
        self._span = start_span(f"{self.kind} {self.name}", op=f"{self.kind}.stream")

    def __enter__(self) -> StreamTracker:
        self._span.__enter__()
        return self

    def __exit__(
        self,
        exc_type: Optional[type[BaseException]],
        exc: Optional[BaseException],
        traceback: Optional[TracebackType],
    ) -> None:
        if exc is not None:
            self.status = "error"
            self._span.set_status("error", type(exc).__name__)
        self.finish()
        self._span.__exit__(exc_type, exc, traceback)

    def chunk(self, size: int = 0) -> None:
        self.chunks += 1
        if self.first_chunk_ms is None:
            self.first_chunk_ms = (time.perf_counter() - self._started) * 1000.0
        if size > 0:
            self.bytes += int(size)

    def finish(self) -> dict[str, Any]:
        duration_ms = (time.perf_counter() - self._started) * 1000.0
        self._span.set_attribute("stream.chunks", self.chunks)
        self._span.set_attribute("stream.bytes", self.bytes)
        if self.first_chunk_ms is not None:
            self._span.set_attribute("stream.first_chunk_ms", self.first_chunk_ms)
        event = {
            "type": "stream",
            "kind": self.kind,
            "name": self.name,
            "chunks": self.chunks,
            "bytes": self.bytes,
            "first_chunk_ms": self.first_chunk_ms,
            "duration_ms": round(duration_ms, 3),
            "status": self.status,
        }
        if self.handler is not None:
            self.handler(event)
        return event


def instrument_stream(
    iterable: Any,
    *,
    name: str,
    kind: str = "stream",
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> Iterator[Any]:
    tracker = StreamTracker(name, kind=kind, handler=handler)
    with tracker:
        try:
            for item in iterable:
                tracker.chunk(_size(item))
                yield item
        except Exception as exc:
            tracker.status = "error"
            tracker._span.set_status("error", type(exc).__name__)
            raise


async def instrument_async_stream(
    iterable: Any,
    *,
    name: str,
    kind: str = "stream",
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> AsyncIterator[Any]:
    tracker = StreamTracker(name, kind=kind, handler=handler)
    tracker.__enter__()
    try:
        async for item in iterable:
            tracker.chunk(_size(item))
            yield item
    except Exception as exc:
        tracker.status = "error"
        tracker._span.set_status("error", type(exc).__name__)
        raise
    finally:
        tracker.finish()
        tracker._span.__exit__(None, None, None)


class WebSocketSession:
    def __init__(
        self,
        name: str,
        *,
        handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    ) -> None:
        self.name = str(name)
        self.handler = handler
        self.sent = 0
        self.received = 0
        self.bytes_sent = 0
        self.bytes_received = 0
        self.status = "ok"
        self._started = time.perf_counter()
        self._span = start_span(f"websocket {self.name}", op="websocket")

    def __enter__(self) -> WebSocketSession:
        self._span.__enter__()
        return self

    def __exit__(
        self,
        exc_type: Optional[type[BaseException]],
        exc: Optional[BaseException],
        traceback: Optional[TracebackType],
    ) -> None:
        if exc is not None:
            self.status = "error"
            self._span.set_status("error", type(exc).__name__)
        self.close()
        self._span.__exit__(exc_type, exc, traceback)

    def record_sent(self, size: int = 0) -> None:
        self.sent += 1
        self.bytes_sent += max(0, int(size))

    def record_received(self, size: int = 0) -> None:
        self.received += 1
        self.bytes_received += max(0, int(size))

    def close(self) -> dict[str, Any]:
        self._span.set_attribute("websocket.sent", self.sent)
        self._span.set_attribute("websocket.received", self.received)
        self._span.set_attribute("websocket.bytes_sent", self.bytes_sent)
        self._span.set_attribute("websocket.bytes_received", self.bytes_received)
        event = {
            "type": "websocket",
            "name": self.name,
            "sent": self.sent,
            "received": self.received,
            "bytes_sent": self.bytes_sent,
            "bytes_received": self.bytes_received,
            "duration_ms": round((time.perf_counter() - self._started) * 1000.0, 3),
            "status": self.status,
        }
        if self.handler is not None:
            self.handler(event)
        return event


def _size(item: Any) -> int:
    if isinstance(item, (bytes, bytearray, str)):
        return len(item)
    return 0


__all__ = [
    "StreamTracker",
    "WebSocketSession",
    "instrument_async_stream",
    "instrument_stream",
]
