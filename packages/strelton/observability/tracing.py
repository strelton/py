from __future__ import annotations

import contextlib
import functools
import http.client
import inspect
import re
import secrets
import sys
import threading
import time
import urllib.parse
import weakref
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Optional

from strelton.core.breadcrumbs import record_http
from strelton.core.import_hook import register_import_callback
from strelton.core.safe_value import sanitize

_TRACEPARENT_RE = re.compile(
    r"^([0-9a-f]{2})-([0-9a-f]{32})-([0-9a-f]{16})-([0-9a-f]{2})(?:-(.*))?$"
)
_B3_RE = re.compile(r"^([0-9a-f]{16}|[0-9a-f]{32})-([0-9a-f]{16})(?:-([0-9a-d]{1}))?$")
_HEX_RE = re.compile(r"^[0-9a-f]+$")
_STATUSES = {"ok", "error", "cancelled", "unset"}
_MAX_ATTRIBUTES = 64
_MAX_LINKS = 32
_MAX_LINK_ATTRIBUTES = 8
_MAX_BAGGAGE = 32
_MAX_BAGGAGE_KEY = 64
_MAX_BAGGAGE_VALUE = 256
_MAX_BAGGAGE_HEADER = 8192
_MAX_TRACESTATE = 512
_MAX_NAME = 512
_MAX_OP = 128

_sink: Optional[Callable[[dict[str, Any]], Any]] = None
_http_sink: Optional[Callable[[dict[str, Any]], Any]] = None
_enabled = False
_sample_rate = 1.0
_sampler: Optional[Callable[[dict[str, Any]], Any]] = None
_instrumented: set[str] = set()
_HTTP_DISABLED: set[str] = set()
_HTTP_MODULES = frozenset(
    {"requests", "urllib3", "httpx", "aiohttp", "httpcore", "curl_cffi", "niquests"}
)
_lock = threading.Lock()
_active_spans: weakref.WeakSet[Span] = weakref.WeakSet()
_active_lock = threading.Lock()


@dataclass(frozen=True)
class TraceContext:
    trace_id: str
    parent_span_id: str
    sampled: bool = True
    tracestate: str = ""
    baggage: Mapping[str, str] = field(default_factory=dict)

    def to_headers(self) -> dict[str, str]:
        return _propagation_headers(
            self.trace_id,
            self.parent_span_id,
            self.sampled,
            self.tracestate,
            self.baggage,
        )

    def as_link(self, attributes: Optional[Mapping[str, Any]] = None) -> dict[str, Any]:
        trace_id = _text(self.trace_id).lower()
        span_id = _text(self.parent_span_id).lower()
        if not _valid_trace(trace_id) or not _valid_span(span_id):
            return {}
        link: dict[str, Any] = {
            "trace_id": _normalize_trace(trace_id),
            "span_id": span_id,
        }
        items = _mapping_items(attributes)
        if items:
            link["attributes"] = {
                _text(key): sanitize(value) for key, value in items[:_MAX_LINK_ATTRIBUTES]
            }
        return link


class Span:
    __slots__ = (
        "__weakref__",
        "_finished",
        "_token",
        "attributes",
        "baggage",
        "end_time",
        "links",
        "name",
        "op",
        "parent_span_id",
        "sampled",
        "span_id",
        "start_time",
        "status",
        "status_message",
        "trace_id",
        "tracestate",
        "truncated",
    )

    def __init__(
        self,
        trace_id: str,
        span_id: str,
        parent_span_id: str,
        name: str,
        op: str,
        sampled: bool,
        tracestate: str = "",
        baggage: Optional[Mapping[str, str]] = None,
    ) -> None:
        self.trace_id = trace_id
        self.span_id = span_id
        self.parent_span_id = parent_span_id
        self.name = name
        self.op = op
        self.sampled = sampled
        self.tracestate = tracestate
        self.baggage = _bounded_baggage(baggage)
        self.start_time = time.time()
        self.end_time: Optional[float] = None
        self.status = "unset"
        self.status_message = ""
        self.attributes: dict[str, Any] = {}
        self.links: list[dict[str, Any]] = []
        self.truncated = False
        self._finished = False
        self._token: Any = None
        with _active_lock:
            _active_spans.add(self)

    def get_attributes(self) -> dict[str, Any]:
        return dict(self.attributes)

    def set_attribute(self, key: str, value: Any) -> None:
        if len(self.attributes) >= _MAX_ATTRIBUTES:
            self.truncated = True
            return
        self.attributes[_text(key)] = sanitize(value)

    def set_attributes(self, attributes: Mapping[str, Any]) -> None:
        for key, value in _mapping_items(attributes):
            self.set_attribute(key, value)

    def remove_attribute(self, key: str) -> None:
        self.attributes.pop(_text(key), None)

    @property
    def active(self) -> bool:
        return not self._finished

    @property
    def start_timestamp(self) -> float:
        return self.start_time

    @property
    def end_timestamp(self) -> Optional[float]:
        return self.end_time

    def set_status(self, status: str, message: str = "") -> None:
        status_text = _text(status)
        self.status = status_text if status_text in _STATUSES else "unset"
        self.status_message = _text(message)[:512] if message is not None else ""

    def add_links(self, links: Sequence[Mapping[str, Any]]) -> None:
        for link in _sequence_items(links):
            if not isinstance(link, Mapping):
                continue
            attributes = _mapping_get(link, "attributes")
            self.add_link(
                _text(_mapping_get(link, "trace_id", "")),
                _text(_mapping_get(link, "span_id", "")),
                attributes if isinstance(attributes, Mapping) else None,
            )

    def add_link(
        self,
        trace_id: str,
        span_id: str,
        attributes: Optional[Mapping[str, Any]] = None,
    ) -> None:
        if len(self.links) >= _MAX_LINKS:
            self.truncated = True
            return
        trace_id = _text(trace_id).lower()
        span_id = _text(span_id).lower()
        if not _valid_trace(trace_id) or not _valid_span(span_id):
            return
        link: dict[str, Any] = {
            "trace_id": _normalize_trace(trace_id),
            "span_id": span_id,
        }
        items = _mapping_items(attributes)
        if items:
            link["attributes"] = {
                _text(key): sanitize(value) for key, value in items[:_MAX_LINK_ATTRIBUTES]
            }
        self.links.append(link)

    def bind(self) -> Span:
        if _enabled and self._token is None:
            self._token = _current_span.set(self)
        return self

    def __enter__(self) -> Span:
        return self.bind()

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if exc is not None:
            self.set_status("error", getattr(exc_type, "__name__", "Exception"))
        self.finish()

    def end(self, end_timestamp: Optional[float] = None) -> None:
        self.finish(end_timestamp)

    def finish(self, end_timestamp: Optional[float] = None) -> None:
        if self._finished:
            return
        self._finished = True
        try:
            self.end_time = float(end_timestamp) if end_timestamp is not None else time.time()
        except Exception:
            self.end_time = time.time()
        token = self._token
        self._token = None
        if token is not None:
            with contextlib.suppress(ValueError, RuntimeError):
                _current_span.reset(token)
        try:
            sampled = bool(self.sampled)
        except Exception:
            sampled = False
        try:
            if not sampled:
                return
            sink = _sink
            if sink is not None:
                try:
                    sink(self.to_dict())
                except Exception:
                    return
        finally:
            with _active_lock:
                _active_spans.discard(self)

    def to_dict(self) -> dict[str, Any]:
        end = self.end_time if self.end_time is not None else self.start_time
        try:
            sampled = bool(self.sampled)
        except Exception:
            sampled = False
        return {
            "type": "span",
            "trace_id": _text(self.trace_id) if self.trace_id is not None else "",
            "span_id": _text(self.span_id) if self.span_id is not None else "",
            "parent_span_id": (
                _text(self.parent_span_id) if self.parent_span_id is not None else ""
            ),
            "name": _text(self.name)[:_MAX_NAME],
            "op": _text(self.op)[:_MAX_OP],
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration_ms": round((end - self.start_time) * 1000.0, 3),
            "status": (
                self.status if _text(self.status) in _STATUSES else "unset"
            ),
            "status_message": _text(self.status_message)[:512],
            "attributes": dict(list(self.attributes.items())[:_MAX_ATTRIBUTES]),
            "links": list(self.links)[:_MAX_LINKS],
            "sampled": sampled,
            "truncated": self.truncated,
            "tracestate": _clean_tracestate(self.tracestate),
            "baggage": _bounded_baggage(self.baggage),
        }

    def __repr__(self) -> str:
        return (
            f"Span(name={self.name!r}, trace_id={self.trace_id}, "
            f"span_id={self.span_id}, status={self.status!r})"
        )


_current_span: ContextVar[Optional[Span]] = ContextVar("strelton_span", default=None)
_force_new_trace: ContextVar[bool] = ContextVar("strelton_new_trace", default=False)
_suppress_http: ContextVar[bool] = ContextVar("strelton_suppress_http", default=False)
_in_http_call: ContextVar[bool] = ContextVar("strelton_in_http_call", default=False)


@contextlib.contextmanager
def _suppress_http_requests() -> Iterator[None]:
    token = _suppress_http.set(True)
    try:
        yield
    finally:
        _suppress_http.reset(token)


def configure_tracing(
    enabled: bool,
    sample_rate: float = 1.0,
    sampler: Optional[Callable[[dict[str, Any]], Any]] = None,
    sink: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> None:
    if not 0.0 <= sample_rate <= 1.0:
        raise ValueError("sample_rate must be between 0 and 1")
    global _enabled, _sample_rate, _sampler, _sink
    with _lock:
        _enabled = bool(enabled)
        _sample_rate = float(sample_rate)
        _sampler = sampler
        if sink is not None:
            _sink = sink


def tracing_enabled() -> bool:
    return _enabled


def _tracing_sampler() -> Optional[Callable[[dict[str, Any]], Any]]:
    return _sampler


def active_span_count() -> int:
    with _active_lock:
        return len(_active_spans)


def set_span_sink(handler: Optional[Callable[[dict[str, Any]], Any]]) -> None:
    global _sink
    with _lock:
        _sink = handler


def current_span() -> Optional[Span]:
    return _current_span.get()


def start_span(
    name: str = "",
    op: str = "function",
    attributes: Optional[Mapping[str, Any]] = None,
    links: Optional[Sequence[Mapping[str, Any]]] = None,
    sampled: Optional[bool] = None,
    start_timestamp: Optional[float] = None,
    bind: bool = True,
    parent_span: Optional[Any] = None,
    trace_context: Optional[TraceContext] = None,
) -> Span:
    trace_context = _coerce_trace_context(trace_context)
    parent_span = _as_span(parent_span)
    if trace_context is not None and parent_span is None:
        return start_transaction(
            name,
            op=op,
            attributes=attributes,
            links=links,
            trace_context=trace_context,
            sampled=sampled,
            start_timestamp=start_timestamp,
            bind=bind,
        )
    if _force_new_trace.get():
        _force_new_trace.set(False)
        return start_transaction(
            name,
            op=op,
            attributes=attributes,
            links=links,
            sampled=sampled,
            start_timestamp=start_timestamp,
            bind=bind,
        )
    parent = parent_span if parent_span is not None else _current_span.get()
    if parent is None:
        return start_transaction(
            name,
            op=op,
            attributes=attributes,
            links=links,
            sampled=sampled,
            start_timestamp=start_timestamp,
            bind=bind,
        )
    if not _enabled:
        sampled = False
    span = _new_span(
        parent.trace_id,
        parent.span_id,
        name,
        op,
        attributes,
        links,
        parent.sampled if sampled is None else sampled,
        parent.tracestate,
        parent.baggage,
        start_timestamp,
    )
    if _truthy(bind):
        span.bind()
    return span


def start_transaction(
    name: str = "",
    op: str = "http.server",
    attributes: Optional[Mapping[str, Any]] = None,
    links: Optional[Sequence[Mapping[str, Any]]] = None,
    trace_context: Optional[TraceContext] = None,
    sampled: Optional[bool] = None,
    start_timestamp: Optional[float] = None,
    bind: bool = True,
    parent_span: Optional[Any] = None,
    source: Optional[str] = None,
    transaction: Optional[str] = None,
    **options: Any,
) -> Span:
    trace_context = _coerce_trace_context(trace_context)
    parent_span = _as_span(parent_span)
    if transaction is not None:
        name = _text(transaction)
    if _force_new_trace.get():
        _force_new_trace.set(False)
    baggage: Mapping[str, str]
    if parent_span is not None:
        trace_id = parent_span.trace_id
        parent_span_id = parent_span.span_id
        tracestate = parent_span.tracestate
        baggage = parent_span.baggage
        if sampled is None:
            sampled = parent_span.sampled
    elif trace_context is not None:
        trace_id = _text(trace_context.trace_id).lower()
        if not _valid_trace(trace_id):
            trace_id = secrets.token_hex(16)
            parent_span_id = ""
        else:
            trace_id = _normalize_trace(trace_id)
            parent_span_id = _text(trace_context.parent_span_id).lower()
            if not _valid_span(parent_span_id):
                parent_span_id = ""
        tracestate = _clean_tracestate(trace_context.tracestate)
        baggage = trace_context.baggage if isinstance(trace_context.baggage, Mapping) else {}
        if sampled is None:
            sampled = trace_context.sampled
    else:
        trace_id = secrets.token_hex(16)
        parent_span_id = ""
        tracestate = ""
        baggage = {}
    if not _enabled:
        sampled = False
    elif sampled is None:
        sampled = _sample(trace_id, name, op)
    span = _new_span(
        trace_id,
        parent_span_id,
        name,
        op,
        attributes,
        links,
        sampled,
        tracestate,
        baggage,
        start_timestamp,
    )
    if source is not None:
        span.set_attribute("transaction.source", source)
    if _truthy(bind):
        span.bind()
    return span


def _trace_decorate(
    func: Callable[..., Any],
    span_name: str,
    op: str,
    attributes: Optional[Mapping[str, Any]],
) -> Callable[..., Any]:
    if inspect.iscoroutinefunction(func):

        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            with start_span(span_name, op=op, attributes=attributes):
                return await func(*args, **kwargs)

        return async_wrapper

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        with start_span(span_name, op=op, attributes=attributes):
            return func(*args, **kwargs)

    return wrapper


def trace(
    func: Any = None,
    *,
    name: Optional[str] = None,
    op: str = "function",
    attributes: Optional[Mapping[str, Any]] = None,
    active: bool = True,
) -> Any:
    if isinstance(func, str):
        name = func
        func = None

    def decorate(target: Callable[..., Any]) -> Callable[..., Any]:
        span_name = name or str(
            getattr(
                target,
                "__qualname__",
                getattr(target, "__name__", "function"),
            )
        )
        return _trace_decorate(target, span_name, op, attributes)

    if func is not None:
        return decorate(func)
    return decorate


def continue_trace(headers: Optional[Mapping[str, Any]]) -> Optional[TraceContext]:
    items = _mapping_items(headers)
    if not items:
        return None
    values = {_text(key).lower(): _text(value) for key, value in items}
    traceparent = values.get("traceparent", "").strip()
    if traceparent:
        match = _TRACEPARENT_RE.match(traceparent)
        if match is not None:
            version, trace_id, parent_span_id, flags, extra = match.groups()
            if version == "00" and extra is not None:
                match = None
            if (
                match is not None
                and version != "ff"
                and _valid_w3c_trace(trace_id)
                and _valid_span(parent_span_id)
            ):
                return TraceContext(
                    trace_id,
                    parent_span_id,
                    bool(int(flags, 16) & 1),
                    _clean_tracestate(values.get("tracestate", "")),
                    _parse_baggage(values.get("baggage", "")),
                )
    b3 = values.get("b3", "").strip()
    if b3:
        match = _B3_RE.match(b3)
        if match is not None:
            trace_id, parent_span_id, flag = match.groups()
            if _valid_trace(trace_id) and _valid_span(parent_span_id):
                return TraceContext(
                    _normalize_trace(trace_id),
                    parent_span_id,
                    flag in {None, "1", "d"},
                    _clean_tracestate(values.get("tracestate", "")),
                    _parse_baggage(values.get("baggage", "")),
                )
    trace_id = values.get("x-b3-traceid", "").strip().lower()
    parent_span_id = values.get("x-b3-spanid", "").strip().lower()
    if _valid_trace(trace_id) and _valid_span(parent_span_id):
        sampled_header = values.get("x-b3-sampled", "1").strip().lower()
        return TraceContext(
            _normalize_trace(trace_id),
            parent_span_id,
            sampled_header in {"1", "true", "d"},
            _clean_tracestate(values.get("tracestate", "")),
            _parse_baggage(values.get("baggage", "")),
        )
    return None


def capture_trace_context() -> Optional[TraceContext]:
    span = _current_span.get()
    if span is None:
        return None
    return TraceContext(
        span.trace_id,
        span.span_id,
        span.sampled,
        _clean_tracestate(span.tracestate),
        _bounded_baggage(span.baggage),
    )


def trace_context_from_otel(span_context: Any) -> Optional[TraceContext]:
    try:
        return _trace_context_from_otel(span_context)
    except Exception:
        return None


def _trace_context_from_otel(span_context: Any) -> Optional[TraceContext]:
    if span_context is None:
        return None
    if isinstance(span_context, Mapping):
        return _trace_context_from_mapping(span_context)
    valid = getattr(span_context, "is_valid", True)
    if callable(valid):
        valid = valid()
    if not valid:
        return None
    trace_id = _otel_id(getattr(span_context, "trace_id", 0), 32)
    span_id = _otel_id(getattr(span_context, "span_id", 0), 16)
    if not _valid_trace(trace_id) or not _valid_span(span_id):
        return None
    flags = getattr(span_context, "trace_flags", 1)
    try:
        sampled = bool(int(flags) & 1)
    except (TypeError, ValueError):
        sampled = bool(getattr(flags, "sampled", True))
    state = getattr(span_context, "trace_state", None)
    if state is None:
        state = getattr(span_context, "tracestate", "")
    return TraceContext(
        trace_id,
        span_id,
        sampled,
        _text(state) if state is not None else "",
    )


def _trace_context_from_mapping(span_context: Mapping[Any, Any]) -> Optional[TraceContext]:
    valid = span_context.get("is_valid", True)
    if callable(valid):
        valid = valid()
    if not valid:
        return None
    trace_id = _otel_id(
        span_context.get("trace_id", span_context.get("traceId", 0)),
        32,
    )
    span_id = _otel_id(
        span_context.get("span_id", span_context.get("spanId", 0)),
        16,
    )
    if not _valid_trace(trace_id) or not _valid_span(span_id):
        return None
    flags = span_context.get("trace_flags", span_context.get("traceFlags", 1))
    try:
        sampled = bool(int(flags) & 1)
    except (TypeError, ValueError):
        sampled = bool(getattr(flags, "sampled", True))
    state = span_context.get(
        "trace_state",
        span_context.get("traceState", span_context.get("tracestate", "")),
    )
    return TraceContext(
        trace_id,
        span_id,
        sampled,
        _text(state) if state is not None else "",
    )


def _otel_id(value: Any, width: int) -> str:
    if isinstance(value, int):
        return f"{value:0{width}x}" if value >= 0 else ""
    text = str(value or "").lower()
    return text if len(text) == width else ""


def propagation_headers(span: Span) -> dict[str, str]:
    candidate = _as_span(span)
    if candidate is None:
        return {}
    return _propagation_headers(
        candidate.trace_id,
        candidate.span_id,
        candidate.sampled,
        candidate.tracestate,
        candidate.baggage,
    )


def _propagation_headers(
    trace_id: str,
    span_id: str,
    sampled: bool,
    tracestate: str,
    baggage: Mapping[str, str],
) -> dict[str, str]:
    trace_id = _text(trace_id).lower()
    span_id = _text(span_id).lower()
    if not _valid_trace(trace_id) or not _valid_span(span_id):
        return {}
    trace_id = _normalize_trace(trace_id)
    headers = {
        "traceparent": f"00-{trace_id}-{span_id}-{'01' if sampled else '00'}",
        "b3": f"{trace_id}-{span_id}-{'1' if sampled else '0'}",
        "x-b3-traceid": trace_id,
        "x-b3-spanid": span_id,
        "x-b3-sampled": "1" if sampled else "0",
    }
    tracestate = _clean_tracestate(tracestate)
    if tracestate:
        headers["tracestate"] = tracestate
    encoded = _encode_baggage(baggage)
    if encoded:
        headers["baggage"] = encoded
    return headers


def _on_http_import(name: str) -> None:
    root = name.split(".", 1)[0]
    if root in _HTTP_DISABLED:
        return
    if root in _HTTP_MODULES and root not in _instrumented:
        instrument_http()


def instrument_http(disabled: Iterable[str] = ()) -> list[str]:
    global _HTTP_DISABLED
    _HTTP_DISABLED = {str(name).lower() for name in disabled or ()}
    patched: list[str] = []
    register_import_callback(_on_http_import)
    with _lock:
        for name, patch_fn in (("http.client", _patch_http_client),):
            if name in _instrumented or name in _HTTP_DISABLED:
                continue
            patch_fn()
            _instrumented.add(name)
            patched.append(name)
        for name, optional_patch in (
            ("requests", _patch_requests),
            ("urllib3", _patch_urllib3),
            ("httpx", _patch_httpx),
            ("aiohttp", _patch_aiohttp),
            ("httpcore", _patch_httpcore),
            ("curl_cffi", _patch_curl_cffi),
            ("niquests", _patch_niquests),
        ):
            if name in _instrumented or name in _HTTP_DISABLED:
                continue
            if optional_patch():
                _instrumented.add(name)
                patched.append(name)
    return patched


def _new_span(
    trace_id: str,
    parent_span_id: str,
    name: str,
    op: str,
    attributes: Optional[Mapping[str, Any]],
    links: Optional[Sequence[Mapping[str, Any]]],
    sampled: bool,
    tracestate: str,
    baggage: Mapping[str, str],
    start_timestamp: Optional[float] = None,
) -> Span:
    span = Span(
        trace_id,
        secrets.token_hex(8),
        parent_span_id,
        name,
        op,
        sampled,
        tracestate,
        baggage,
    )
    if start_timestamp is not None:
        with contextlib.suppress(Exception):
            span.start_time = float(start_timestamp)
    for key, value in _mapping_items(attributes):
        span.set_attribute(key, value)
    span.add_links(links if isinstance(links, Sequence) else ())
    return span


def _sample(trace_id: str, name: str = "", op: str = "") -> bool:
    if not _enabled:
        return False
    rate = _sample_rate
    sampler = _sampler
    if sampler is not None:
        try:
            value = sampler(
                {
                    "transaction_context": {"name": name, "op": op},
                    "parent_sampled": None,
                }
            )
        except Exception:
            value = None
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            with contextlib.suppress(Exception):
                rate = max(0.0, min(1.0, float(value)))
    if rate >= 1.0:
        return True
    if rate <= 0.0:
        return False
    return int(trace_id[:16], 16) % 10000 < int(rate * 10000)


def new_trace() -> None:
    _force_new_trace.set(True)


def _truthy(value: Any) -> bool:
    try:
        return bool(value)
    except Exception:
        return False


def _coerce_trace_context(value: Any) -> Optional[TraceContext]:
    return value if isinstance(value, TraceContext) else None


def _as_span(value: Any) -> Optional[Span]:
    return value if isinstance(value, Span) else None


def _sequence_items(value: Any) -> list[Any]:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        return []
    try:
        return list(value)
    except Exception:
        return []


def _mapping_get(value: Any, key: str, default: Any = None) -> Any:
    if not isinstance(value, Mapping):
        return default
    try:
        return value.get(key, default)
    except Exception:
        return default


def _mapping_items(value: Any) -> list[tuple[Any, Any]]:
    if not isinstance(value, Mapping):
        return []
    try:
        return list(value.items())
    except Exception:
        return []


def _text(value: Any) -> str:
    if isinstance(value, bytes):
        return value.decode("latin-1")
    try:
        return str(value)
    except Exception:
        return ""


def _valid_trace(trace_id: str) -> bool:
    return (
        len(trace_id) in {16, 32}
        and trace_id != "0" * len(trace_id)
        and _HEX_RE.match(trace_id) is not None
    )


def _valid_w3c_trace(trace_id: str) -> bool:
    return len(trace_id) == 32 and trace_id != "0" * 32 and _HEX_RE.match(trace_id) is not None


def _valid_span(span_id: str) -> bool:
    return len(span_id) == 16 and span_id != "0" * 16 and _HEX_RE.match(span_id) is not None


def _normalize_trace(trace_id: str) -> str:
    return trace_id.rjust(32, "0")


def _clean_tracestate(value: str) -> str:
    text = "" if value is None else _text(value)
    return text.replace("\r", "").replace("\n", "")[:_MAX_TRACESTATE]


def _bounded_baggage(baggage: Any) -> dict[str, str]:
    items = _mapping_items(baggage)
    bounded: dict[str, str] = {}
    for index, (key, value) in enumerate(items):
        if index >= _MAX_BAGGAGE:
            break
        name = _text(key)[:_MAX_BAGGAGE_KEY]
        if name:
            bounded[name] = _text(value)[:_MAX_BAGGAGE_VALUE]
    return bounded


def _encode_baggage(baggage: Any) -> str:
    items = _mapping_items(baggage)
    parts: list[str] = []
    total = 0
    for index, (key, value) in enumerate(items):
        if index >= _MAX_BAGGAGE:
            break
        name = urllib.parse.quote(_text(key)[:_MAX_BAGGAGE_KEY], safe="")
        if not name:
            continue
        pair = f"{name}={urllib.parse.quote(_text(value)[:_MAX_BAGGAGE_VALUE], safe='')}"
        addition = len(pair) + (1 if parts else 0)
        if total + addition > _MAX_BAGGAGE_HEADER:
            break
        parts.append(pair)
        total += addition
    return ",".join(parts)


def _parse_baggage(value: str) -> dict[str, str]:
    baggage: dict[str, str] = {}
    header = "" if value is None else _text(value)
    for item in header[:_MAX_BAGGAGE_HEADER].split(",")[:_MAX_BAGGAGE]:
        key, separator, raw = item.partition("=")
        key = urllib.parse.unquote(key.strip())
        if not separator or not key or len(key) > _MAX_BAGGAGE_KEY:
            continue
        value = raw.split(";", 1)[0].strip()
        baggage[key] = urllib.parse.unquote(value)[:_MAX_BAGGAGE_VALUE]
    return baggage


def _safe_url(url: str) -> str:
    try:
        parsed = urllib.parse.urlsplit(url)
    except ValueError:
        return "/"
    host = parsed.hostname or ""
    if parsed.port:
        host = f"{host}:{parsed.port}"
    path = parsed.path or "/"
    if parsed.scheme and host:
        return f"{parsed.scheme}://{host}{path}"
    return path


def _status(response: Any) -> int:
    for name in ("status", "status_code", "code"):
        value = getattr(response, name, None)
        if value is not None:
            try:
                return int(value)
            except (TypeError, ValueError):
                continue
    return 0


def set_http_sink(handler: Optional[Callable[[dict[str, Any]], Any]]) -> None:
    global _http_sink
    _http_sink = handler


def _retry_count(response: Any) -> int:
    count = 0
    history = getattr(response, "history", None)
    if isinstance(history, (list, tuple)):
        count += len(history)
    raw = getattr(response, "raw", None)
    retries = getattr(raw, "retries", None)
    retry_history = getattr(retries, "history", None)
    if isinstance(retry_history, (list, tuple)):
        count += len(retry_history)
    return count


def _emit_http_call(
    method: str,
    url: str,
    started: float,
    *,
    response: Any = None,
    error: Optional[BaseException] = None,
) -> None:
    sink = _http_sink
    if sink is None:
        return
    event: dict[str, Any] = {
        "type": "http_client",
        "method": method.upper(),
        "url": url,
        "duration_ms": round((time.perf_counter() - started) * 1000.0, 3),
        "status": _status(response) if response is not None else 0,
        "error_type": type(error).__name__ if error is not None else "",
        "retry_count": _retry_count(response) if response is not None else 0,
    }
    try:
        sink(event)
    except Exception:
        return


def _start_http_span(method: str, url: str) -> Optional[Span]:
    if not tracing_enabled():
        return None
    span = start_span(
        f"{method.upper()} {url}",
        op="http.client",
        attributes={"http.method": method.upper(), "http.url": url},
    )
    span.__enter__()
    return span


def _finish_http_span(
    span: Optional[Span],
    method: str,
    url: str,
    response: Any = None,
    error: Optional[BaseException] = None,
) -> None:
    if span is not None:
        if error is not None:
            span.set_status("error", type(error).__name__)
        elif response is not None:
            _mark_status(span, response)
        span.finish()
    if response is not None:
        record_http(method.upper(), url, _status(response))


def _mark_status(span: Span, response: Any) -> None:
    status = _status(response)
    span.set_attribute("http.status_code", status)
    if status >= 500:
        span.set_status("error", f"HTTP {status}")
    elif status:
        span.set_status("ok")
    if status:
        record_http(
            str(span.attributes.get("http.method", "")),
            str(span.attributes.get("http.url", "")),
            status,
        )


def _patch_http_client() -> None:
    original_request = http.client.HTTPConnection.request
    original_getresponse = http.client.HTTPConnection.getresponse

    def request(
        self: Any,
        method: str,
        url: str,
        body: Any = None,
        headers: Any = None,
        *,
        encode_chunked: bool = False,
    ) -> Any:
        if _suppress_http.get() or _in_http_call.get() or not tracing_enabled():
            return original_request(
                self,
                method,
                url,
                body=body,
                headers=headers,
                encode_chunked=encode_chunked,
            )
        scheme = "https" if isinstance(self, http.client.HTTPSConnection) else "http"
        authority = f"{self.host}:{self.port}" if self.port else str(self.host or "")
        target = url if url.startswith(("http://", "https://")) else f"{scheme}://{authority}{url}"
        safe = _safe_url(target)
        span = start_span(
            f"{method} {safe}",
            op="http.client",
            attributes={"http.method": method, "http.url": safe},
        )
        span.__enter__()
        try:
            merged = dict(headers or {})
            merged.update(propagation_headers(span))
            result = original_request(
                self,
                method,
                url,
                body=body,
                headers=merged,
                encode_chunked=encode_chunked,
            )
        except BaseException as exc:
            span.set_status("error", type(exc).__name__)
            span.finish()
            raise
        self._strelton_span = span
        return result

    def getresponse(self: Any, *args: Any, **kwargs: Any) -> Any:
        span = getattr(self, "_strelton_span", None)
        try:
            response = original_getresponse(self, *args, **kwargs)
        except BaseException as exc:
            if span is not None:
                span.set_status("error", type(exc).__name__)
                span.finish()
                delattr(self, "_strelton_span")
            raise
        if span is not None:
            _mark_status(span, response)
            span.finish()
            delattr(self, "_strelton_span")
        return response

    for attribute, replacement in (
        ("request", request),
        ("getresponse", getresponse),
    ):
        setattr(http.client.HTTPConnection, attribute, replacement)


def _patch_requests() -> bool:
    module = sys.modules.get("requests")
    sessions = sys.modules.get("requests.sessions")
    if module is None and sessions is None:
        return False
    if sessions is None:
        sessions = getattr(module, "sessions", None)
    if sessions is None:
        return False
    original = sessions.Session.request

    def request(self: Any, method: str, url: Any, **kwargs: Any) -> Any:
        if _suppress_http.get():
            return original(self, method, url, **kwargs)
        safe = _safe_url(str(url))
        started = time.perf_counter()
        span = _start_http_span(method, safe)
        nested = _in_http_call.get()
        token = _in_http_call.set(True)
        try:
            if span is not None:
                headers = dict(kwargs.get("headers") or {})
                headers.update(propagation_headers(span))
                kwargs["headers"] = headers
            response = original(self, method, url, **kwargs)
        except BaseException as exc:
            _in_http_call.reset(token)
            if not nested:
                _finish_http_span(span, method, safe, error=exc)
                _emit_http_call(method, safe, started, error=exc)
            raise
        _in_http_call.reset(token)
        if not nested:
            _finish_http_span(span, method, safe, response=response)
            _emit_http_call(method, safe, started, response=response)
        return response

    sessions.Session.request = request
    return True


def _patch_urllib3() -> bool:
    pool_module = sys.modules.get("urllib3.connectionpool")
    if pool_module is None:
        return False
    original = pool_module.HTTPConnectionPool.urlopen

    def urlopen(
        self: Any,
        method: str,
        url: str,
        body: Any = None,
        headers: Any = None,
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        if _suppress_http.get():
            return original(self, method, url, body, headers, *args, **kwargs)
        scheme = getattr(self, "scheme", "http")
        safe = _safe_url(f"{scheme}://{self.host}:{self.port}{url}")
        started = time.perf_counter()
        span = _start_http_span(method, safe)
        nested = _in_http_call.get()
        token = _in_http_call.set(True)
        try:
            merged = dict(headers or {})
            if span is not None:
                merged.update(propagation_headers(span))
            response = original(self, method, url, body, merged, *args, **kwargs)
        except BaseException as exc:
            _in_http_call.reset(token)
            if not nested:
                _finish_http_span(span, method, safe, error=exc)
                _emit_http_call(method, safe, started, error=exc)
            raise
        _in_http_call.reset(token)
        if not nested:
            _finish_http_span(span, method, safe, response=response)
            _emit_http_call(method, safe, started, response=response)
        return response

    pool_module.HTTPConnectionPool.urlopen = urlopen
    return True


def _patch_httpx() -> bool:
    module = sys.modules.get("httpx")
    if module is None:
        return False
    client = getattr(module, "Client", None)
    async_client = getattr(module, "AsyncClient", None)
    if client is None and async_client is None:
        return False
    if client is not None:
        original = client.request

        def request(self: Any, method: str, url: Any, **kwargs: Any) -> Any:
            if _suppress_http.get():
                return original(self, method, url, **kwargs)
            safe = _safe_url(str(url))
            started = time.perf_counter()
            span = _start_http_span(method, safe)
            nested = _in_http_call.get()
            token = _in_http_call.set(True)
            try:
                if span is not None:
                    headers = dict(kwargs.get("headers") or {})
                    headers.update(propagation_headers(span))
                    kwargs["headers"] = headers
                response = original(self, method, url, **kwargs)
            except BaseException as exc:
                _in_http_call.reset(token)
                if not nested:
                    _finish_http_span(span, method, safe, error=exc)
                    _emit_http_call(method, safe, started, error=exc)
                raise
            _in_http_call.reset(token)
            if not nested:
                _finish_http_span(span, method, safe, response=response)
                _emit_http_call(method, safe, started, response=response)
            return response

        client.request = request
    if async_client is not None:
        original_async = async_client.request

        async def async_request(
            self: Any,
            method: str,
            url: Any,
            **kwargs: Any,
        ) -> Any:
            if _suppress_http.get():
                return await original_async(self, method, url, **kwargs)
            safe = _safe_url(str(url))
            started = time.perf_counter()
            span = _start_http_span(method, safe)
            nested = _in_http_call.get()
            token = _in_http_call.set(True)
            try:
                if span is not None:
                    headers = dict(kwargs.get("headers") or {})
                    headers.update(propagation_headers(span))
                    kwargs["headers"] = headers
                response = await original_async(self, method, url, **kwargs)
            except BaseException as exc:
                _in_http_call.reset(token)
                if not nested:
                    _finish_http_span(span, method, safe, error=exc)
                    _emit_http_call(method, safe, started, error=exc)
                raise
            _in_http_call.reset(token)
            if not nested:
                _finish_http_span(span, method, safe, response=response)
                _emit_http_call(method, safe, started, response=response)
            return response

        async_client.request = async_request
    return True


def _patch_aiohttp() -> bool:
    module = sys.modules.get("aiohttp")
    if module is None:
        return False
    client_session = getattr(module, "ClientSession", None)
    if client_session is None:
        return False
    original = client_session._request

    async def _request(
        self: Any,
        method: str,
        str_or_url: Any,
        **kwargs: Any,
    ) -> Any:
        if _suppress_http.get():
            return await original(self, method, str_or_url, **kwargs)
        safe = _safe_url(str(str_or_url))
        started = time.perf_counter()
        span = _start_http_span(method, safe)
        nested = _in_http_call.get()
        token = _in_http_call.set(True)
        try:
            if span is not None:
                headers = dict(kwargs.get("headers") or {})
                headers.update(propagation_headers(span))
                kwargs["headers"] = headers
            response = await original(self, method, str_or_url, **kwargs)
        except BaseException as exc:
            _in_http_call.reset(token)
            if not nested:
                _finish_http_span(span, method, safe, error=exc)
                _emit_http_call(method, safe, started, error=exc)
            raise
        _in_http_call.reset(token)
        if not nested:
            _finish_http_span(span, method, safe, response=response)
            _emit_http_call(method, safe, started, response=response)
        return response

    client_session._request = _request
    return True


def _patch_sync_session_request(session_class: Any) -> bool:
    original = getattr(session_class, "request", None)
    if not callable(original) or getattr(original, "_strelton_patched", False):
        return False

    def request(self: Any, method: str, url: Any, **kwargs: Any) -> Any:
        if _suppress_http.get():
            return original(self, method, url, **kwargs)
        safe = _safe_url(str(url))
        started = time.perf_counter()
        span = _start_http_span(method, safe)
        nested = _in_http_call.get()
        token = _in_http_call.set(True)
        try:
            if span is not None:
                headers = dict(kwargs.get("headers") or {})
                headers.update(propagation_headers(span))
                kwargs["headers"] = headers
            response = original(self, method, url, **kwargs)
        except BaseException as exc:
            _in_http_call.reset(token)
            if not nested:
                _finish_http_span(span, method, safe, error=exc)
                _emit_http_call(method, safe, started, error=exc)
            raise
        _in_http_call.reset(token)
        if not nested:
            _finish_http_span(span, method, safe, response=response)
            _emit_http_call(method, safe, started, response=response)
        return response

    marker = "_strelton_patched"
    setattr(request, marker, True)
    session_class.request = request
    return True


def _patch_curl_cffi() -> bool:
    module = sys.modules.get("curl_cffi.requests") or sys.modules.get("curl_cffi")
    session = getattr(module, "Session", None) if module is not None else None
    if session is None:
        return False
    return _patch_sync_session_request(session)


def _patch_niquests() -> bool:
    module = sys.modules.get("niquests.sessions") or sys.modules.get("niquests")
    session = getattr(module, "Session", None) if module is not None else None
    if session is None:
        return False
    return _patch_sync_session_request(session)


def _patch_httpcore() -> bool:
    module = sys.modules.get("httpcore")
    if module is None:
        return False
    patched = False
    sync_pool = getattr(module, "ConnectionPool", None)
    if sync_pool is not None:
        sync_original = getattr(sync_pool, "handle_request", None)
        if callable(sync_original) and not getattr(sync_original, "_strelton_patched", False):

            def handle(self: Any, request: Any) -> Any:
                return _httpcore_request(self, request, sync_original)

            marker = "_strelton_patched"
            setattr(handle, marker, True)
            sync_pool.handle_request = handle
            patched = True
    async_pool = getattr(module, "AsyncConnectionPool", None)
    if async_pool is not None:
        async_original = getattr(async_pool, "handle_async_request", None)
        if callable(async_original) and not getattr(async_original, "_strelton_patched", False):

            async def handle_async(self: Any, request: Any) -> Any:
                return await _httpcore_request_async(self, request, async_original)

            marker = "_strelton_patched"
            setattr(handle_async, marker, True)
            async_pool.handle_async_request = handle_async
            patched = True
    return patched


def _httpcore_url(request: Any) -> tuple[str, str]:
    url = getattr(request, "url", None)
    scheme = getattr(url, "scheme", b"http")
    host = getattr(url, "host", b"")
    port = getattr(url, "port", None)
    target = getattr(url, "target", b"/")
    scheme_text = scheme.decode("latin-1") if isinstance(scheme, bytes) else str(scheme)
    host_text = host.decode("latin-1") if isinstance(host, bytes) else str(host)
    target_text = target.decode("latin-1") if isinstance(target, bytes) else str(target)
    authority = f"{host_text}:{port}" if port else host_text
    method = getattr(request, "method", "GET")
    if isinstance(method, bytes):
        method = method.decode("latin-1")
    return _safe_url(f"{scheme_text}://{authority}{target_text}"), str(method)


def _httpcore_request(connection: Any, request: Any, original: Callable[..., Any]) -> Any:
    if _suppress_http.get() or _in_http_call.get():
        return original(connection, request)
    safe, method = _httpcore_url(request)
    started = time.perf_counter()
    span = _start_http_span(method, safe)
    token = _in_http_call.set(True)
    try:
        response = original(connection, request)
    except BaseException as exc:
        _in_http_call.reset(token)
        _finish_http_span(span, method, safe, error=exc)
        _emit_http_call(method, safe, started, error=exc)
        raise
    _in_http_call.reset(token)
    _finish_http_span(span, method, safe, response=response)
    _emit_http_call(method, safe, started, response=response)
    return response


async def _httpcore_request_async(
    connection: Any,
    request: Any,
    original: Callable[..., Any],
) -> Any:
    if _suppress_http.get() or _in_http_call.get():
        return await original(connection, request)
    safe, method = _httpcore_url(request)
    started = time.perf_counter()
    span = _start_http_span(method, safe)
    token = _in_http_call.set(True)
    try:
        response = await original(connection, request)
    except BaseException as exc:
        _in_http_call.reset(token)
        _finish_http_span(span, method, safe, error=exc)
        _emit_http_call(method, safe, started, error=exc)
        raise
    _in_http_call.reset(token)
    _finish_http_span(span, method, safe, response=response)
    _emit_http_call(method, safe, started, response=response)
    return response


__all__ = [
    "Span",
    "TraceContext",
    "active_span_count",
    "capture_trace_context",
    "configure_tracing",
    "continue_trace",
    "current_span",
    "instrument_http",
    "new_trace",
    "propagation_headers",
    "set_http_sink",
    "set_span_sink",
    "start_span",
    "start_transaction",
    "trace",
    "trace_context_from_otel",
    "tracing_enabled",
]
