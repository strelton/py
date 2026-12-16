from __future__ import annotations

import hashlib
import json
from typing import Any

REQUIRED = ("event_id", "timestamp", "platform", "sdk", "environment", "release")


def _base(kind: str, index: int) -> dict[str, Any]:
    event_id = hashlib.sha256(f"{kind}:{index}".encode()).hexdigest()[:32]
    return {
        "event_id": event_id,
        "timestamp": 1700000000.0 + index,
        "platform": "python",
        "sdk": {"name": "strelton.canary", "version": "1.0"},
        "environment": "canary",
        "release": "canary",
        "type": kind,
        "level": "error",
    }


def error_canary() -> dict[str, Any]:
    event = _base("error", 1)
    event["exception"] = {
        "values": [
            {
                "type": "RuntimeError",
                "value": "canary error",
                "mechanism": {"type": "canary", "handled": False},
            }
        ]
    }
    return event


def message_canary() -> dict[str, Any]:
    event = _base("message", 2)
    event["message"] = "canary message"
    return event


def transaction_canary() -> dict[str, Any]:
    event = _base("transaction", 3)
    event["transaction"] = "GET /canary"
    event["contexts"] = {"trace": {"trace_id": "a" * 32, "span_id": "b" * 16}}
    return event


def span_canary() -> dict[str, Any]:
    event = _base("span", 4)
    event["name"] = "canary-span"
    event["op"] = "canary"
    event["contexts"] = {"trace": {"trace_id": "c" * 32, "span_id": "d" * 16}}
    return event


def log_canary() -> dict[str, Any]:
    event = _base("log", 5)
    event["message"] = "canary log"
    event["level"] = "info"
    return event


def metric_canary() -> dict[str, Any]:
    event = _base("metric", 6)
    event["name"] = "canary.metric"
    event["value"] = 1.0
    event["unit"] = "count"
    return event


def session_canary() -> dict[str, Any]:
    event = _base("session", 7)
    event["session_id"] = "e" * 32
    event["status"] = "ok"
    return event


def check_in_canary() -> dict[str, Any]:
    event = _base("check_in", 8)
    event["check_in_id"] = "f" * 32
    event["monitor_slug"] = "canary-monitor"
    event["status"] = "ok"
    return event


def build_canaries() -> dict[str, dict[str, Any]]:
    return {
        "error": error_canary(),
        "message": message_canary(),
        "transaction": transaction_canary(),
        "span": span_canary(),
        "log": log_canary(),
        "metric": metric_canary(),
        "session": session_canary(),
        "check_in": check_in_canary(),
    }


def validate_canary(event: dict[str, Any]) -> list[str]:
    return [field for field in REQUIRED if field not in event]


def digest_canaries(canaries: dict[str, dict[str, Any]]) -> str:
    payload = json.dumps(canaries, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


__all__ = [
    "REQUIRED",
    "build_canaries",
    "check_in_canary",
    "digest_canaries",
    "error_canary",
    "log_canary",
    "message_canary",
    "metric_canary",
    "session_canary",
    "span_canary",
    "transaction_canary",
    "validate_canary",
]
