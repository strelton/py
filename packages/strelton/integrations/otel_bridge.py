import importlib
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Optional

_STATUS_CODES = {
    "unset": "STATUS_CODE_UNSET",
    "ok": "STATUS_CODE_OK",
    "error": "STATUS_CODE_ERROR",
}
_KINDS = {
    "server": "SPAN_KIND_SERVER",
    "client": "SPAN_KIND_CLIENT",
    "producer": "SPAN_KIND_PRODUCER",
    "consumer": "SPAN_KIND_CONSUMER",
    "internal": "SPAN_KIND_INTERNAL",
}


class OTelError(ValueError):
    pass


@dataclass
class OTelBridge:
    exporter: Optional[Callable[[dict[str, Any]], Any]] = None
    resource: Mapping[str, Any] = field(default_factory=dict)
    otel_tracer: Any = None
    _exported: int = field(default=0, init=False)
    _failed: int = field(default=0, init=False)
    _lock: threading.Lock = field(
        default_factory=threading.Lock,
        init=False,
        repr=False,
    )

    def export(self, span: Any) -> Optional[dict[str, Any]]:
        try:
            payload = to_otel_span(span, resource=self.resource)
            if self.otel_tracer is not None:
                export_to_otel(payload, self.otel_tracer)
            if self.exporter is not None:
                self.exporter(payload)
        except Exception:
            with self._lock:
                self._failed += 1
            return None
        with self._lock:
            self._exported += 1
        return payload

    def export_many(self, spans: list[Any]) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for span in spans:
            payload = self.export(span)
            if payload is not None:
                result.append(payload)
        return result

    def stats(self) -> dict[str, int]:
        with self._lock:
            return {"exported": self._exported, "failed": self._failed}


def to_otel_span(
    span: Any,
    *,
    resource: Optional[Mapping[str, Any]] = None,
) -> dict[str, Any]:
    data = span.to_dict() if hasattr(span, "to_dict") else span
    if not isinstance(data, Mapping):
        raise OTelError("span must be a mapping or expose to_dict")
    trace_id = _identifier(data.get("trace_id"), 32, "trace_id")
    span_id = _identifier(data.get("span_id"), 16, "span_id")
    parent = data.get("parent_span_id") or ""
    parent_span_id = (
        _identifier(parent, 16, "parent_span_id") if parent else None
    )
    start = _timestamp(data.get("start_time"))
    end = _timestamp(data.get("end_time") or data.get("start_time"))
    status = str(data.get("status", "unset")).lower()
    payload: dict[str, Any] = {
        "trace_id": trace_id,
        "span_id": span_id,
        "parent_span_id": parent_span_id,
        "name": str(data.get("name", "")),
        "kind": _KINDS.get(str(data.get("op", "")).lower(), "SPAN_KIND_INTERNAL"),
        "start_time_unix_nano": start,
        "end_time_unix_nano": end,
        "attributes": dict(data.get("attributes") or {}),
        "status": {
            "code": _STATUS_CODES.get(status, "STATUS_CODE_UNSET"),
            "message": str(data.get("status_message", "")),
        },
        "links": _links(data.get("links") or []),
    }
    if resource:
        payload["resource"] = dict(resource)
    return payload


def export_to_otel(payload: dict[str, Any], tracer: Any) -> Any:
    try:
        module = importlib.import_module("opentelemetry.trace")
    except ImportError as exc:
        raise OTelError("opentelemetry-api is not installed") from exc
    link_type = module.Link
    span_context = module.SpanContext
    span_kind = module.SpanKind
    status_type = module.Status
    status_code_enum = module.StatusCode
    kind = getattr(
        span_kind,
        str(payload.get("kind", "SPAN_KIND_INTERNAL")).removeprefix("SPAN_KIND_"),
        span_kind.INTERNAL,
    )
    status = payload.get("status", {})
    code = str(status.get("code", "STATUS_CODE_UNSET")).removeprefix("STATUS_CODE_")
    status_code = {
        "OK": status_code_enum.OK,
        "ERROR": status_code_enum.ERROR,
    }.get(code, status_code_enum.UNSET)
    links = []
    for link in payload.get("links", []):
        links.append(
            link_type(
                span_context(
                    trace_id=int(str(link["trace_id"]), 16),
                    span_id=int(str(link["span_id"]), 16),
                    is_remote=True,
                ),
                dict(link.get("attributes") or {}),
            )
        )
    attributes = {
        str(key): value
        for key, value in dict(payload.get("attributes") or {}).items()
        if isinstance(value, (str, bool, int, float))
    }
    span = tracer.start_span(
        str(payload.get("name", "")),
        kind=kind,
        attributes=attributes,
        links=links,
    )
    span.set_status(status_type(status_code, str(status.get("message", ""))))
    span.end()
    return span


def _identifier(value: Any, length: int, field_name: str) -> str:
    text = str(value or "")
    lowered = text.lower()
    if len(lowered) != length or any(
        character not in "0123456789abcdef" for character in lowered
    ):
        raise OTelError(f"{field_name} must be {length} hexadecimal characters")
    return text.lower()


def _timestamp(value: Any) -> int:
    try:
        return int(float(value) * 1_000_000_000)
    except (TypeError, ValueError) as exc:
        raise OTelError("span timestamps must be numeric") from exc


def _links(values: Any) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for value in values:
        if not isinstance(value, Mapping):
            continue
        result.append(
            {
                "trace_id": _identifier(value.get("trace_id"), 32, "link trace_id"),
                "span_id": _identifier(value.get("span_id"), 16, "link span_id"),
                "attributes": dict(value.get("attributes") or {}),
            }
        )
    return result


__all__ = ["OTelBridge", "OTelError", "export_to_otel", "to_otel_span"]
