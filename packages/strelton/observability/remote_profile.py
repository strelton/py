from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Optional

_SENDER = Callable[[dict[str, Any]], Any]


@dataclass(frozen=True)
class RemoteProfileRequest:
    process_id: int
    interval_ms: float
    duration_ms: float
    approval_id: str
    max_samples: int = 200
    depth: int = 8
    include_idle: bool = False

    def __post_init__(self) -> None:
        if type(self.process_id) is not int or self.process_id <= 0:
            raise ValueError("process_id must be a positive integer")
        _positive("interval_ms", self.interval_ms)
        _positive("duration_ms", self.duration_ms)
        if not isinstance(self.approval_id, str) or not self.approval_id.strip():
            raise ValueError("approval_id is required")
        if type(self.max_samples) is not int or self.max_samples < 1:
            raise ValueError("max_samples must be positive")
        if type(self.depth) is not int or self.depth < 1:
            raise ValueError("depth must be positive")

    def as_dict(self) -> dict[str, Any]:
        return {
            "process_id": self.process_id,
            "interval_ms": round(float(self.interval_ms), 3),
            "duration_ms": round(float(self.duration_ms), 3),
            "approval_id": self.approval_id.strip()[:128],
            "max_samples": self.max_samples,
            "depth": self.depth,
            "include_idle": self.include_idle,
        }


@dataclass(frozen=True)
class RemoteProfileSample:
    module: str
    function: str
    line: int
    count: int

    def as_dict(self) -> dict[str, Any]:
        return {
            "module": self.module,
            "function": self.function,
            "line": self.line,
            "count": self.count,
        }


@dataclass(frozen=True)
class RemoteProfileResult:
    approved: bool
    status: str
    samples: tuple[RemoteProfileSample, ...] = ()
    dropped: int = 0
    reason: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "approved": self.approved,
            "status": self.status,
            "samples": len(self.samples),
            "total": sum(sample.count for sample in self.samples),
            "dropped": self.dropped,
            "reason": self.reason,
            "top": [sample.as_dict() for sample in self.samples[:10]],
        }


class RemoteProfiler:
    def __init__(
        self,
        sender: _SENDER,
        *,
        max_samples: int = 200,
        max_depth: int = 16,
    ) -> None:
        if max_samples < 1 or max_depth < 1:
            raise ValueError("remote profiler limits must be positive")
        self.sender = sender
        self.max_samples = int(max_samples)
        self.max_depth = int(max_depth)

    def sample(self, request: RemoteProfileRequest) -> RemoteProfileResult:
        if request.max_samples > self.max_samples:
            raise ValueError("request exceeds max_samples")
        if request.depth > self.max_depth:
            raise ValueError("request exceeds max_depth")
        try:
            response = self.sender(
                {"type": "remote_profile_request", **request.as_dict()}
            )
        except Exception:
            return RemoteProfileResult(False, "error", reason="sender_error")
        if not isinstance(response, Mapping):
            return RemoteProfileResult(False, "error", reason="invalid_response")
        if not bool(response.get("approved")):
            reason = response.get("reason", "not_approved")
            return RemoteProfileResult(
                False,
                "denied",
                reason=str(reason)[:64] if isinstance(reason, str) else "not_approved",
            )
        samples, dropped = _samples(response.get("samples"), request.max_samples)
        return RemoteProfileResult(True, "ok", samples, dropped)


def remote_profile_event(
    request: RemoteProfileRequest,
    result: RemoteProfileResult,
    *,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> dict[str, Any]:
    event = {
        "type": "remote_profile",
        "request": request.as_dict(),
        "result": result.as_dict(),
    }
    if handler is not None:
        handler(event)
    return event


def _samples(value: Any, limit: int) -> tuple[tuple[RemoteProfileSample, ...], int]:
    if not isinstance(value, (list, tuple)):
        return (), 0
    rows: list[RemoteProfileSample] = []
    dropped = 0
    for item in value:
        if len(rows) >= limit:
            dropped += 1
            continue
        if not isinstance(item, Mapping):
            dropped += 1
            continue
        module = _text(item.get("module"))
        function = _text(item.get("function"))
        line = item.get("line")
        count = item.get("count", 1)
        if (
            module is None
            or function is None
            or type(line) is not int
            or line < 0
            or type(count) is not int
            or count < 1
        ):
            dropped += 1
            continue
        rows.append(RemoteProfileSample(module, function, line, count))
    return tuple(rows), dropped


def _text(value: Any) -> Optional[str]:
    if not isinstance(value, str) or not value.strip():
        return None
    return value.strip()[:128]


def _positive(label: str, value: float) -> None:
    if isinstance(value, bool):
        raise ValueError(f"{label} must be positive")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label} must be positive") from exc
    if number != number or abs(number) == float("inf") or number <= 0:
        raise ValueError(f"{label} must be positive")


__all__ = [
    "RemoteProfileRequest",
    "RemoteProfileResult",
    "RemoteProfileSample",
    "RemoteProfiler",
    "remote_profile_event",
]
