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
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Optional

from strelton.core.breadcrumbs import record_http
from strelton.core.import_hook import register_import_callback
from strelton.core.safe_value import format_attribute

_TRACEPARENT_RE = re.compile(
    r"^([0-9a-f]{2})-([0-9a-f]{32})-([0-9a-f]{16})-([0-9a-f]{2})$"
)
_SENTRY_TRACE_RE = re.compile(
    r"^([0-9a-f]{32})-([0-9a-f]{16})(?:-([01]))?(?:-[0-9a-f]+)?$"
)
_B3_RE = re.compile(r"^([0-9a-f]{16}|[0-9a-f]{32})-([0-9a-f]{16})(?:-([0-9a-d]{1}))?$")
_SIGNED_HEADERS_RE = re.compile(r"SignedHeaders=([^,\s]+)", re.IGNORECASE)
_STATUSES = frozenset({"ok", "error", "cancelled", "unset"})
_MAX_ATTRIBUTES = 64
_MAX_LINKS = 32
_MAX_LINK_ATTRIBUTES = 8
_MAX_BAGGAGE = 32
_MAX_BAGGAGE_KEY = 64
_MAX_BAGGAGE_VALUE = 256

_sink: Optional[Callable[[dict[str, Any]], Any]] = None
_http_sink: Optional[Callable[[dict[str, Any]], Any]] = None
_enabled = False
_sample_rate = 1.0
_sampler: Optional[Callable[[dict[str, Any]], Any]] = None
_instrumented: set[str] = set()
_HTTP_MODULES = frozenset(
    {"requests", "urllib3", "httpx", "aiohttp", "httpcore", "curl_cffi", "niquests"}
)
_lock = threading.Lock()


@dataclass(frozen=True)
class TraceContext:
    trace_id: str
    parent_span_id: str
    sampled: bool = True
    tracestate: str = ""
    baggage: Mapping[str, str] = field(default_factory=dict)


class Span:
    __slots__ = (
        "_finished",
        "_span_id",
        "_token",
        "_trace_id",
        "attributes",
        "baggage",
        "end_time",
        "links",
        "name",
        "op",
        "parent_span_id",
        "sampled",
        "start_time",
        "status",
        "status_message",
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
        self._trace_id = trace_id
        self._span_id = span_id
        self.parent_span_id = parent_span_id
        self.name = name
        self.op = op
        self.sampled = sampled
        self.tracestate = tracestate
        self.baggage = dict(baggage or {})
        self.start_time = time.time()
        self.end_time: Optional[float] = None
        self.status = "unset"
        self.status_message = ""
        self.attributes: dict[str, Any] = {}
        self.links: list[dict[str, Any]] = []
        self.truncated = False
        self._finished = False
        self._token: Any = None

    @property
    def trace_id(self) -> str:
        if not self._trace_id:
            self._trace_id = secrets.token_hex(16)
        return self._trace_id

    @trace_id.setter
    def trace_id(self, value: str) -> None:
        self._trace_id = value

    @property
    def span_id(self) -> str:
        if not self._span_id:
            self._span_id = secrets.token_hex(8)
        return self._span_id

    @span_id.setter
    def span_id(self, value: str) -> None:
        self._span_id = value

    def get_attributes(self) -> dict[str, Any]:
        return dict(self.attributes)

    def set_attribute(self, key: str, value: Any) -> None:
        if len(self.attributes) >= _MAX_ATTRIBUTES:
            self.truncated = True
            return
        self.attributes[str(key)] = format_attribute(value)

    def set_attributes(self, attributes: Mapping[str, Any]) -> None:
        for key, value in attributes.items():
            self.set_attribute(key, value)

    def remove_attribute(self, key: str) -> None:
        self.attributes.pop(str(key), None)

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
        self.status = status if status in _STATUSES else "unset"
        self.status_message = str(message)[:512] if message else ""

    def add_links(self, links: Sequence[Mapping[str, Any]]) -> None:
        for link in links:
            attributes = link.get("attributes")
            self.add_link(
                str(link.get("trace_id", "")),
                str(link.get("span_id", "")),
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
        link: dict[str, Any] = {"trace_id": trace_id, "span_id": span_id}
        if attributes:
            link["attributes"] = {
                str(key): format_attribute(value)
                for key, value in list(attributes.items())[:_MAX_LINK_ATTRIBUTES]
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
        self.end_time = float(end_timestamp) if end_timestamp is not None else time.time()
        token = self._token
        self._token = None
        if token is not None:
            with contextlib.suppress(ValueError, RuntimeError, LookupError):
                _current_span.reset(token)
        if not self.sampled:
            return
        sink = _sink
        if sink is not None:
            try:
                sink(self.to_dict())
            except Exception:
                return

    def to_dict(self) -> dict[str, Any]:
        end = self.end_time if self.end_time is not None else self.start_time
        return {
            "type": "span",
            "trace_id": self.trace_id,
            "span_id": self.span_id,
            "parent_span_id": self.parent_span_id,
            "name": self.name,
            "op": self.op,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration_ms": round((end - self.start_time) * 1000.0, 3),
            "status": self.status,
            "status_message": self.status_message,
            "attributes": dict(self.attributes),
            "links": list(self.links),
            "sampled": self.sampled,
            "truncated": self.truncated,
            "tracestate": self.tracestate,
            "baggage": dict(self.baggage),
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
) -> None:
    if not 0.0 <= sample_rate <= 1.0:
        raise ValueError("sample_rate must be between 0 and 1")
    global _enabled, _sample_rate, _sampler
    with _lock:
        _enabled = bool(enabled)
        _sample_rate = float(sample_rate)
        _sampler = sampler


def tracing_enabled() -> bool:
    return _enabled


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
) -> Span:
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
    if bind:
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
    if transaction is not None:
        name = str(transaction)
    if _force_new_trace.get():
        _force_new_trace.set(False)
    if parent_span is not None:
        trace_id = parent_span.trace_id
        parent_span_id = parent_span.span_id
        tracestate = parent_span.tracestate
        baggage = parent_span.baggage
        if sampled is None:
            sampled = parent_span.sampled
    elif trace_context is not None:
        trace_id = trace_context.trace_id
        parent_span_id = trace_context.parent_span_id
        tracestate = trace_context.tracestate
        baggage = trace_context.baggage
        if sampled is None:
            sampled = trace_context.sampled
    else:
        trace_id = ""
        parent_span_id = ""
        tracestate = ""
        baggage = {}
    if not _enabled:
        sampled = False
    elif sampled is None:
        trace_id = trace_id or secrets.token_hex(16)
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
    if source:
        span.set_attribute("transaction.source", source)
    if bind:
        span.bind()
    return span


def _trace_decorate(
    func: Callable[..., Any],
    span_name: str,
    op: str,
    attributes: Optional[Mapping[str, Any]],
) -> Callable[..., Any]:
    if inspect.isasyncgenfunction(func):

        @functools.wraps(func)
        async def async_generator_wrapper(*args: Any, **kwargs: Any) -> Any:
            with start_span(span_name, op=op, attributes=attributes):
                async for item in func(*args, **kwargs):
                    yield item

        return async_generator_wrapper

    if inspect.isgeneratorfunction(func):

        @functools.wraps(func)
        def generator_wrapper(*args: Any, **kwargs: Any) -> Any:
            with start_span(span_name, op=op, attributes=attributes):
                yield from func(*args, **kwargs)

        return generator_wrapper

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
        descriptor = None
        if isinstance(target, (staticmethod, classmethod)):
            descriptor = type(target)
            target = target.__func__
        span_name = name or str(
            getattr(
                target,
                "__qualname__",
                getattr(target, "__name__", "function"),
            )
        )
        wrapped = _trace_decorate(target, span_name, op, attributes)
        return descriptor(wrapped) if descriptor is not None else wrapped

    if func is not None:
        return decorate(func)
    return decorate


def _first_header_value(value: str) -> str:
    if "," not in value:
        return value.strip()
    for part in value.split(","):
        part = part.strip()
        if part:
            return part
    return ""


def continue_trace(headers: Mapping[str, Any]) -> Optional[TraceContext]:
    values = {str(key).lower(): _text(value) for key, value in headers.items()}
    baggage = _parse_baggage(values.get("baggage", ""))
    sentry_trace = _first_header_value(values.get("sentry-trace", ""))
    if sentry_trace.startswith("00-") and sentry_trace.endswith("-00"):
        sentry_trace = sentry_trace[3:-3]
    if sentry_trace:
        match = _SENTRY_TRACE_RE.match(sentry_trace)
        if match is not None:
            trace_id, parent_span_id, sampled = match.groups()
            if _valid_trace(trace_id) and _valid_span(parent_span_id):
                return TraceContext(
                    trace_id,
                    parent_span_id,
                    sampled != "0",
                    values.get("tracestate", ""),
                    baggage,
                )
    traceparent = _first_header_value(values.get("traceparent", ""))
    if traceparent:
        match = _TRACEPARENT_RE.match(traceparent)
        if match is not None:
            version, trace_id, parent_span_id, flags = match.groups()
            if (
                version != "ff"
                and _valid_trace(trace_id)
                and _valid_span(parent_span_id)
            ):
                return TraceContext(
                    trace_id,
                    parent_span_id,
                    bool(int(flags, 16) & 1),
                    values.get("tracestate", ""),
                    baggage,
                )
    b3 = _first_header_value(values.get("b3", ""))
    if b3:
        match = _B3_RE.match(b3)
        if match is not None:
            trace_id, parent_span_id, flag = match.groups()
            if _valid_trace(trace_id) and _valid_span(parent_span_id):
                return TraceContext(
                    _normalize_trace(trace_id),
                    parent_span_id,
                    flag in {None, "1", "d"},
                    values.get("tracestate", ""),
                    baggage,
                )
    trace_id = _first_header_value(values.get("x-b3-traceid", ""))
    parent_span_id = _first_header_value(values.get("x-b3-spanid", ""))
    if _valid_trace(trace_id) and _valid_span(parent_span_id):
        sampled_header = _first_header_value(
            values.get("x-b3-sampled", "1")
        ).lower()
        return TraceContext(
            _normalize_trace(trace_id),
            parent_span_id,
            sampled_header in {"1", "true", "d"},
            values.get("tracestate", ""),
            baggage,
        )
    return None


def propagation_headers(span: Span) -> dict[str, str]:
    sampled = "1" if span.sampled else "0"
    headers = {
        "sentry-trace": f"{span.trace_id}-{span.span_id}-{sampled}",
        "traceparent": (
            f"00-{span.trace_id}-{span.span_id}-"
            f"{'01' if span.sampled else '00'}"
        ),
        "b3": f"{span.trace_id}-{span.span_id}-{sampled}",
        "x-b3-traceid": span.trace_id,
        "x-b3-spanid": span.span_id,
        "x-b3-sampled": "1" if span.sampled else "0",
    }
    if span.tracestate:
        headers["tracestate"] = span.tracestate
    if span.baggage:
        headers["baggage"] = _serialize_baggage(span.baggage)
    return headers


def _serialize_baggage(baggage: Mapping[str, Any]) -> str:
    return ",".join(
        f"{urllib.parse.quote(str(key), safe='')}="
        f"{urllib.parse.quote(str(value), safe='')}"
        for key, value in baggage.items()
    )


def _signed_headers(headers: Mapping[str, Any]) -> frozenset[str]:
    authorization = ""
    for key, value in headers.items():
        if str(key).lower() == "authorization":
            authorization = str(value)
            break
    if not authorization.upper().startswith("AWS4-HMAC-SHA256"):
        return frozenset()
    match = _SIGNED_HEADERS_RE.search(authorization)
    if match is None:
        return frozenset()
    return frozenset(
        part.strip().lower() for part in match.group(1).split(";") if part.strip()
    )


def _baggage_key(item: str) -> str:
    return urllib.parse.unquote(item.partition("=")[0].strip()).lower()


def _inject_propagation(headers: Any, span: Span) -> dict[str, Any]:
    merged = dict(headers or {})
    signed = _signed_headers(merged)
    propagation = {
        name: value
        for name, value in propagation_headers(span).items()
        if name.lower() not in signed
    }
    existing = ""
    for key, value in merged.items():
        name = str(key).lower()
        if name == "sentry-trace" and str(value):
            propagation.pop("sentry-trace", None)
        elif name == "baggage":
            existing = str(value)
    if existing:
        items = [item.strip() for item in existing.split(",") if item.strip()]
        if "baggage" in signed or any(
            _baggage_key(item).startswith("sentry-") for item in items
        ):
            propagation.pop("baggage", None)
        elif span.baggage:
            incoming_keys = {str(key).lower() for key in span.baggage}
            kept = [
                item for item in items if _baggage_key(item) not in incoming_keys
            ]
            kept.append(propagation["baggage"])
            propagation["baggage"] = ",".join(kept)
    merged.update(propagation)
    return merged


def _on_http_import(name: str) -> None:
    root = name.split(".", 1)[0]
    if root in _HTTP_MODULES and root not in _instrumented:
        instrument_http()


def instrument_http() -> list[str]:
    patched: list[str] = []
    register_import_callback(_on_http_import)
    with _lock:
        for name, patch_fn in (
            ("http.client", _patch_http_client),
        ):
            if name in _instrumented:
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
            if name in _instrumented:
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
        "",
        parent_span_id,
        name,
        op,
        sampled,
        tracestate,
        baggage,
    )
    if start_timestamp is not None:
        span.start_time = float(start_timestamp)
    for key, value in (attributes or {}).items():
        span.set_attribute(key, value)
    for link in links or ():
        link_attributes = link.get("attributes")
        span.add_link(
            str(link.get("trace_id", "")),
            str(link.get("span_id", "")),
            link_attributes if isinstance(link_attributes, Mapping) else None,
        )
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
            rate = max(0.0, min(1.0, float(value)))
    if rate >= 1.0:
        return True
    if rate <= 0.0:
        return False
    return int(trace_id[:16], 16) % 10000 < int(rate * 10000)


def new_trace() -> None:
    _force_new_trace.set(True)


def _text(value: Any) -> str:
    if isinstance(value, bytes):
        return value.decode("latin-1")
    return str(value)


def _valid_trace(trace_id: str) -> bool:
    return len(trace_id) in {16, 32} and trace_id != "0" * len(trace_id)


def _valid_span(span_id: str) -> bool:
    return len(span_id) == 16 and span_id != "0" * 16


def _normalize_trace(trace_id: str) -> str:
    return trace_id.rjust(32, "0")


def _parse_baggage(value: str) -> dict[str, str]:
    baggage: dict[str, str] = {}
    for item in value.split(",")[:_MAX_BAGGAGE]:
        key, separator, raw = item.partition("=")
        key = urllib.parse.unquote(key.strip())
        if not separator or not key or len(key) > _MAX_BAGGAGE_KEY:
            continue
        baggage[key] = urllib.parse.unquote(raw.strip())[:_MAX_BAGGAGE_VALUE]
    return baggage


def _safe_url(url: str) -> str:
    try:
        parsed = urllib.parse.urlsplit(url)
    except ValueError:
        return "/"
    try:
        port = parsed.port
    except ValueError:
        port = None
    host = parsed.hostname or ""
    if ":" in host:
        host = f"[{host}]"
    if port is not None:
        host = f"{host}:{port}"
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
    elif response is not None:
        record_http(method.upper(), url, _status(response))


def _mark_status(span: Span, response: Any) -> None:
    status = _status(response)
    span.set_attribute("http.status_code", status)
    span.set_attribute("http.response.status_code", status)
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
    original_read = http.client.HTTPResponse.read
    original_close = http.client.HTTPResponse.close

    def finish_response(response: Any) -> None:
        span = getattr(response, "_strelton_span", None)
        if span is None:
            return
        response._strelton_span = None
        span.finish()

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
        authority = (
            f"{self.host}:{self.port}"
            if self.port
            else str(self.host or "")
        )
        url_text = _text(url) if url is not None else ""
        target = (
            url_text
            if url_text.startswith(("http://", "https://"))
            else f"{scheme}://{authority}{url_text}"
        )
        safe = _safe_url(target)
        span = start_span(
            f"{method} {safe}",
            op="http.client",
            attributes={"http.method": method, "http.url": safe},
        )
        span.__enter__()
        try:
            merged = _inject_propagation(headers, span)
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
            length = getattr(response, "length", None)
            has_body = bool(getattr(response, "chunked", False)) or (
                isinstance(length, int) and length > 0
            )
            if has_body:
                response.__dict__["_strelton_span"] = span
            else:
                span.finish()
            delattr(self, "_strelton_span")
        return response

    def read(self: Any, *args: Any, **kwargs: Any) -> Any:
        try:
            return original_read(self, *args, **kwargs)
        finally:
            span = getattr(self, "_strelton_span", None)
            if span is not None and (
                getattr(self, "fp", None) is None or getattr(self, "closed", False)
            ):
                finish_response(self)

    def close(self: Any) -> Any:
        try:
            return original_close(self)
        finally:
            finish_response(self)

    for attribute, replacement in (
        ("request", request),
        ("getresponse", getresponse),
    ):
        setattr(http.client.HTTPConnection, attribute, replacement)
    for attribute, replacement in (
        ("read", read),
        ("close", close),
    ):
        setattr(http.client.HTTPResponse, attribute, replacement)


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
        if _suppress_http.get() or _in_http_call.get():
            return original(self, method, url, **kwargs)
        safe = _safe_url(str(url))
        started = time.perf_counter()
        span = _start_http_span(method, safe)
        token = _in_http_call.set(True)
        try:
            if span is not None:
                headers = _inject_propagation(kwargs.get("headers"), span)
                kwargs["headers"] = headers
            response = original(self, method, url, **kwargs)
        except BaseException as exc:
            _in_http_call.reset(token)
            _finish_http_span(span, method, safe, error=exc)
            _emit_http_call(method, safe, started, error=exc)
            raise
        _in_http_call.reset(token)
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
        if _suppress_http.get() or _in_http_call.get():
            return original(self, method, url, body, headers, *args, **kwargs)
        scheme = getattr(self, "scheme", "http")
        safe = _safe_url(f"{scheme}://{self.host}:{self.port}{url}")
        started = time.perf_counter()
        span = _start_http_span(method, safe)
        token = _in_http_call.set(True)
        try:
            merged = dict(headers or {})
            if span is not None:
                merged = _inject_propagation(merged, span)
            response = original(self, method, url, body, merged, *args, **kwargs)
        except BaseException as exc:
            _in_http_call.reset(token)
            _finish_http_span(span, method, safe, error=exc)
            _emit_http_call(method, safe, started, error=exc)
            raise
        _in_http_call.reset(token)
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
            if _suppress_http.get() or _in_http_call.get():
                return original(self, method, url, **kwargs)
            safe = _safe_url(str(url))
            started = time.perf_counter()
            span = _start_http_span(method, safe)
            token = _in_http_call.set(True)
            try:
                if span is not None:
                    headers = _inject_propagation(kwargs.get("headers"), span)
                    kwargs["headers"] = headers
                response = original(self, method, url, **kwargs)
            except BaseException as exc:
                _in_http_call.reset(token)
                _finish_http_span(span, method, safe, error=exc)
                _emit_http_call(method, safe, started, error=exc)
                raise
            _in_http_call.reset(token)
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
            if _suppress_http.get() or _in_http_call.get():
                return await original_async(self, method, url, **kwargs)
            safe = _safe_url(str(url))
            started = time.perf_counter()
            span = _start_http_span(method, safe)
            token = _in_http_call.set(True)
            try:
                if span is not None:
                    headers = _inject_propagation(kwargs.get("headers"), span)
                    kwargs["headers"] = headers
                response = await original_async(self, method, url, **kwargs)
            except BaseException as exc:
                _in_http_call.reset(token)
                _finish_http_span(span, method, safe, error=exc)
                _emit_http_call(method, safe, started, error=exc)
                raise
            _in_http_call.reset(token)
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
        if _suppress_http.get() or _in_http_call.get():
            return await original(self, method, str_or_url, **kwargs)
        safe = _safe_url(str(str_or_url))
        started = time.perf_counter()
        span = _start_http_span(method, safe)
        token = _in_http_call.set(True)
        try:
            if span is not None:
                headers = _inject_propagation(kwargs.get("headers"), span)
                kwargs["headers"] = headers
            response = await original(self, method, str_or_url, **kwargs)
        except BaseException as exc:
            _in_http_call.reset(token)
            _finish_http_span(span, method, safe, error=exc)
            _emit_http_call(method, safe, started, error=exc)
            raise
        _in_http_call.reset(token)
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
        if _suppress_http.get() or _in_http_call.get():
            return original(self, method, url, **kwargs)
        safe = _safe_url(str(url))
        started = time.perf_counter()
        span = _start_http_span(method, safe)
        token = _in_http_call.set(True)
        try:
            if span is not None:
                headers = _inject_propagation(kwargs.get("headers"), span)
                kwargs["headers"] = headers
            response = original(self, method, url, **kwargs)
        except BaseException as exc:
            _in_http_call.reset(token)
            _finish_http_span(span, method, safe, error=exc)
            _emit_http_call(method, safe, started, error=exc)
            raise
        _in_http_call.reset(token)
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
        if callable(async_original) and not getattr(
            async_original, "_strelton_patched", False
        ):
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
    "tracing_enabled",
]
