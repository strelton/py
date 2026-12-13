from __future__ import annotations

import json
import os
import socket
import stat
from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Optional


class HostAgentError(ValueError):
    pass


@dataclass(frozen=True)
class HostIdentity:
    host_id: str
    process_id: int
    boot_id: str
    deploy_id: str
    service: str = ""
    environment: str = ""

    def __post_init__(self) -> None:
        if not self.host_id or not isinstance(self.host_id, str):
            raise HostAgentError("host_id is required")
        if type(self.process_id) is not int or self.process_id <= 0:
            raise HostAgentError("process_id must be a positive integer")
        if not self.deploy_id or not isinstance(self.deploy_id, str):
            raise HostAgentError("deploy_id is required")

    def as_dict(self) -> dict[str, Any]:
        result = {
            "host_id": self.host_id,
            "process_id": self.process_id,
            "boot_id": self.boot_id,
            "deploy_id": self.deploy_id,
        }
        if self.service:
            result["service"] = self.service
        if self.environment:
            result["environment"] = self.environment
        return result


@dataclass(frozen=True)
class CorrelationBlock:
    trace_id: str = ""
    span_id: str = ""
    request_id: str = ""
    session_id: str = ""
    user_hash: str = ""

    def __post_init__(self) -> None:
        if self.trace_id and not _hex(self.trace_id, 32):
            raise HostAgentError("trace_id must be 32 hexadecimal characters")
        if self.span_id and not _hex(self.span_id, 16):
            raise HostAgentError("span_id must be 16 hexadecimal characters")
        if self.trace_id:
            object.__setattr__(self, "trace_id", self.trace_id.lower())
        if self.span_id:
            object.__setattr__(self, "span_id", self.span_id.lower())

    def as_dict(self) -> dict[str, str]:
        values = {
            "trace_id": self.trace_id,
            "span_id": self.span_id,
            "request_id": self.request_id,
            "session_id": self.session_id,
            "user_hash": self.user_hash,
        }
        return {key: value for key, value in values.items() if value}


@dataclass
class HostAgentLink:
    identity: HostIdentity
    sender: Optional[Callable[[dict[str, Any]], Any]] = None
    max_queue: int = 1000
    _queue: deque[dict[str, Any]] = field(
        default_factory=deque,
        init=False,
        repr=False,
    )
    _sent: int = field(default=0, init=False)
    _failed: int = field(default=0, init=False)

    def __post_init__(self) -> None:
        if self.max_queue < 1:
            raise HostAgentError("max_queue must be at least one")

    @property
    def deploy_id(self) -> str:
        return self.identity.deploy_id

    def correlation(self, **values: Any) -> CorrelationBlock:
        return CorrelationBlock(**values)

    def enqueue(
        self,
        event: Mapping[str, Any],
        correlation: Optional[CorrelationBlock | Mapping[str, Any]] = None,
    ) -> dict[str, Any]:
        if not isinstance(event, Mapping):
            raise HostAgentError("event must be a mapping")
        if len(self._queue) >= self.max_queue:
            raise HostAgentError("host agent queue is full")
        block = _block(correlation)
        envelope = {
            "type": "host-event",
            "deploy_id": self.identity.deploy_id,
            "identity": self.identity.as_dict(),
            "correlation": block.as_dict(),
            "event": dict(event),
        }
        self._queue.append(envelope)
        return envelope

    def flush(self) -> int:
        if self.sender is None:
            return 0
        sent = 0
        while self._queue:
            envelope = self._queue[0]
            try:
                self.sender(envelope)
            except Exception:
                self._failed += 1
                break
            self._queue.popleft()
            self._sent += 1
            sent += 1
        return sent

    def close(self) -> int:
        return self.flush()

    def stats(self) -> dict[str, int]:
        return {
            "queued": len(self._queue),
            "sent": self._sent,
            "failed": self._failed,
        }


class SocketSender:
    def __init__(
        self,
        path: str,
        *,
        timeout: float = 1.0,
        max_bytes: int = 1024 * 1024,
    ) -> None:
        if not path:
            raise HostAgentError("socket path is required")
        self.path = path
        self.timeout = timeout
        self.max_bytes = max(1, int(max_bytes))

    def __call__(self, envelope: dict[str, Any]) -> None:
        info = os.stat(self.path)
        if not stat.S_ISSOCK(info.st_mode):
            raise HostAgentError("host agent path is not a socket")
        if info.st_mode & 0o077:
            raise HostAgentError("host agent socket permissions are too open")
        payload = json.dumps(
            envelope,
            sort_keys=True,
            default=str,
        ).encode("utf-8") + b"\n"
        if len(payload) > self.max_bytes:
            raise HostAgentError("host agent envelope is too large")
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(self.timeout)
            client.connect(self.path)
            client.sendall(payload)


def new_identity(
    *,
    deploy_id: Optional[str] = None,
    service: Optional[str] = None,
    environment: Optional[str] = None,
) -> HostIdentity:
    host = socket.gethostname()
    boot = _read_boot_id()
    return HostIdentity(
        host_id=host,
        process_id=os.getpid(),
        boot_id=boot,
        deploy_id=(
            deploy_id
            or os.environ.get("STRELTON_DEPLOY_ID", "")
            or _fallback_deploy(host, boot)
        ),
        service=service or os.environ.get("STRELTON_SERVICE", ""),
        environment=environment or os.environ.get("STRELTON_ENVIRONMENT", ""),
    )


def _block(
    value: Optional[CorrelationBlock | Mapping[str, Any]],
) -> CorrelationBlock:
    if value is None:
        return CorrelationBlock()
    if isinstance(value, CorrelationBlock):
        return value
    if isinstance(value, Mapping):
        return CorrelationBlock(**dict(value))
    raise HostAgentError("correlation must be a block or mapping")


def _read_boot_id() -> str:
    try:
        with open("/proc/sys/kernel/random/boot_id", encoding="utf-8") as handle:
            return handle.read().strip()
    except OSError:
        return ""


def _fallback_deploy(host: str, boot: str) -> str:
    suffix = boot[:8] if boot else str(os.getpid())
    return f"{host}-{suffix}"


def _hex(value: str, length: int) -> bool:
    return len(value) == length and all(
        character in "0123456789abcdef" for character in value.lower()
    )


__all__ = [
    "CorrelationBlock",
    "HostAgentError",
    "HostAgentLink",
    "HostIdentity",
    "SocketSender",
    "new_identity",
]
