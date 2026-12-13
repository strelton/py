import base64
import hashlib
from dataclasses import dataclass
from typing import Any, Optional

_DEFAULT_TYPES = frozenset(
    {
        "application/json",
        "application/pdf",
        "image/gif",
        "image/jpeg",
        "image/png",
        "text/csv",
        "text/plain",
    }
)


@dataclass(frozen=True)
class AttachmentPolicy:
    allowed_types: frozenset[str] = _DEFAULT_TYPES
    max_bytes: int = 1024 * 1024
    max_count: int = 10
    include_content: bool = False


@dataclass(frozen=True)
class Attachment:
    name: str
    content_type: str
    data: bytes
    sha256: str

    @property
    def size(self) -> int:
        return len(self.data)


def capture_attachment(
    name: str,
    data: bytes,
    *,
    content_type: str = "application/octet-stream",
    policy: Optional[AttachmentPolicy] = None,
    include_content: Optional[bool] = None,
) -> dict[str, Any]:
    active = policy or AttachmentPolicy()
    normalized_name = str(name).strip()
    if not normalized_name or "/" in normalized_name or "\\" in normalized_name:
        raise ValueError("attachment name must be a plain file name")
    if not isinstance(data, (bytes, bytearray)):
        raise TypeError("attachment data must be bytes")
    if len(data) > active.max_bytes:
        raise ValueError("attachment exceeds the size limit")
    normalized_type = str(content_type).split(";", 1)[0].strip().lower()
    if normalized_type not in active.allowed_types:
        raise ValueError("attachment type is not allowed")
    payload = bytes(data)
    attachment = Attachment(
        normalized_name,
        normalized_type,
        payload,
        hashlib.sha256(payload).hexdigest(),
    )
    include = active.include_content if include_content is None else include_content
    result: dict[str, Any] = {
        "name": attachment.name,
        "content_type": attachment.content_type,
        "size": attachment.size,
        "sha256": attachment.sha256,
    }
    if include:
        result["data"] = base64.b64encode(payload).decode("ascii")
    return result


def attach(
    event: dict[str, Any],
    attachment: dict[str, Any],
    *,
    policy: Optional[AttachmentPolicy] = None,
) -> dict[str, Any]:
    active = policy or AttachmentPolicy()
    items = event.setdefault("attachments", [])
    if not isinstance(items, list):
        raise ValueError("event attachments must be a list")
    if len(items) >= active.max_count:
        event["attachments_dropped"] = int(event.get("attachments_dropped", 0)) + 1
        return event
    items.append(dict(attachment))
    return event


__all__ = ["Attachment", "AttachmentPolicy", "attach", "capture_attachment"]
