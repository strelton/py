import json
import urllib.parse
import urllib.request
from typing import Any, Optional

from strelton.core.dedupe import event_fingerprint

_FILTER_MARKERS = ("[Filtered]", "[REDACTED]", "[redacted]")
_TRUNCATION_MARKERS = ("__truncated__",)


def explain_event(
    event: dict[str, Any],
    *,
    sample_rate: Optional[float] = None,
) -> dict[str, Any]:
    event_id = str(event.get("event_id", ""))
    event_type = str(event.get("event_type") or event.get("type") or "unknown")
    redaction = _redaction_summary(event)
    grouping = _grouping_summary(event)
    sampling = {
        "sample_rate": sample_rate,
        "sampled": event.get("sampled", "not_recorded"),
    }
    built = {
        "event_id": event_id,
        "event_type": event_type,
        "sdk": event.get("sdk", {}),
        "environment": event.get("environment", ""),
        "release": event.get("release", ""),
        "process": event.get("process", {}),
        "scope_keys": sorted(
            event.get("scope", {}).keys()
            if isinstance(event.get("scope"), dict)
            else []
        ),
        "breadcrumbs": len(event.get("breadcrumbs", []))
        if isinstance(event.get("breadcrumbs"), list)
        else 0,
    }
    return {
        "event_id": event_id,
        "event_type": event_type,
        "summary": f"{event_type} event {event_id or '(no id)'}",
        "built": built,
        "redaction": redaction,
        "sampling": sampling,
        "grouping": grouping,
    }


def fetch_event(url: str, token: str, *, timeout: float = 5.0) -> dict[str, Any]:
    if not token:
        raise ValueError("an API token is required")
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "Authorization": f"Bearer {token}",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        raise ValueError("event payload is too large")
    event = json.loads(raw)
    if not isinstance(event, dict):
        raise ValueError("event payload must be an object")
    return event


def event_url(base: str, event_id: str) -> str:
    return base.rstrip("/") + "/events/" + urllib.parse.quote(event_id, safe="")


def explain_text(explanation: dict[str, Any]) -> str:
    built = explanation.get("built", {})
    redaction = explanation.get("redaction", {})
    sampling = explanation.get("sampling", {})
    grouping = explanation.get("grouping", {})
    lines = [
        f"Event: {explanation.get('event_id') or '(no id)'}",
        f"Type: {explanation.get('event_type')}",
        f"Built: {json.dumps(built, sort_keys=True, default=str)}",
        f"Redaction: {json.dumps(redaction, sort_keys=True)}",
        f"Sampling: {json.dumps(sampling, sort_keys=True)}",
        f"Grouping: {json.dumps(grouping, sort_keys=True)}",
    ]
    return "\n".join(lines)


def _redaction_summary(value: Any, prefix: str = "", depth: int = 0) -> dict[str, Any]:
    if depth > 8:
        return {"filtered_fields": [], "truncated_fields": [], "filtered": 0, "truncated": 0}
    filtered: list[str] = []
    truncated: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            name = f"{prefix}.{key}" if prefix else str(key)
            if item in _FILTER_MARKERS:
                filtered.append(name)
            elif item in _TRUNCATION_MARKERS:
                truncated.append(name)
            else:
                child = _redaction_summary(item, name, depth + 1)
                filtered.extend(child["filtered_fields"])
                truncated.extend(child["truncated_fields"])
    elif isinstance(value, list):
        for index, item in enumerate(value):
            name = f"{prefix}[{index}]" if prefix else f"[{index}]"
            if item in _FILTER_MARKERS:
                filtered.append(name)
            elif item in _TRUNCATION_MARKERS:
                truncated.append(name)
            else:
                child = _redaction_summary(item, name, depth + 1)
                filtered.extend(child["filtered_fields"])
                truncated.extend(child["truncated_fields"])
    return {
        "filtered_fields": filtered[:50],
        "truncated_fields": truncated[:50],
        "filtered": len(filtered),
        "truncated": len(truncated),
    }


def _grouping_summary(event: dict[str, Any]) -> dict[str, Any]:
    dedupe = event.get("dedupe")
    suppressed = 0
    fingerprint = ""
    if isinstance(dedupe, dict):
        suppressed = int(dedupe.get("suppressed", 0) or 0)
        fingerprint = str(dedupe.get("fingerprint", ""))
    if not fingerprint and (
        event.get("event_type") == "exception"
        or event.get("type") == "exception"
    ):
        fingerprint = event_fingerprint(event)
    return {
        "fingerprint": fingerprint,
        "suppressed": suppressed,
        "grouped": bool(fingerprint),
    }


__all__ = ["event_url", "explain_event", "explain_text", "fetch_event"]
