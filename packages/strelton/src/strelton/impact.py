import hashlib
import hmac
from dataclasses import dataclass, field
from typing import Any, Optional

_NAMESPACES = frozenset({"user", "tenant", "session"})
_MIN_SALT = 16
_MIN_LENGTH = 16
_MAX_LENGTH = 64


class ImpactError(ValueError):
    pass


@dataclass(frozen=True)
class ImpactContext:
    user_hash: Optional[str] = field(default=None, repr=False)
    tenant_hash: Optional[str] = field(default=None, repr=False)
    session_hash: Optional[str] = field(default=None, repr=False)

    def as_dict(self) -> dict[str, str]:
        values = {
            "user_hash": self.user_hash,
            "tenant_hash": self.tenant_hash,
            "session_hash": self.session_hash,
        }
        return {key: value for key, value in values.items() if value}


class ImpactHasher:
    def __init__(self, salt: Any, *, length: int = 32) -> None:
        self._salt = _salt_bytes(salt)
        if not _MIN_LENGTH <= int(length) <= _MAX_LENGTH:
            raise ImpactError("hash length must be between 16 and 64")
        self.length = int(length)

    def hash_value(self, namespace: str, value: Any) -> str:
        if namespace not in _NAMESPACES:
            raise ImpactError(f"unsupported impact namespace: {namespace}")
        text = _value_text(value)
        message = namespace.encode("ascii") + b"\0" + text
        digest = hmac.new(self._salt, message, hashlib.sha256).hexdigest()
        return digest[: self.length]

    def user(self, value: Any) -> str:
        return self.hash_value("user", value)

    def tenant(self, value: Any) -> str:
        return self.hash_value("tenant", value)

    def session(self, value: Any) -> str:
        return self.hash_value("session", value)

    def context(
        self,
        *,
        user_id: Any = None,
        tenant_id: Any = None,
        session_id: Any = None,
    ) -> ImpactContext:
        return ImpactContext(
            user_hash=self.user(user_id) if user_id is not None else None,
            tenant_hash=self.tenant(tenant_id) if tenant_id is not None else None,
            session_hash=self.session(session_id) if session_id is not None else None,
        )


def _salt_bytes(salt: Any) -> bytes:
    if isinstance(salt, str):
        raw = salt.encode("utf-8")
    elif isinstance(salt, (bytes, bytearray, memoryview)):
        raw = bytes(salt)
    else:
        raise ImpactError("salt must be text or bytes")
    if len(raw) < _MIN_SALT:
        raise ImpactError("salt must be at least 16 bytes")
    return raw


def _value_text(value: Any) -> bytes:
    if isinstance(value, str):
        text = value
    elif isinstance(value, (bytes, bytearray, memoryview)):
        raw = bytes(value)
        if not raw:
            raise ImpactError("impact value must not be empty")
        return raw
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        text = str(value)
    else:
        raise ImpactError("impact value must be text, bytes or a number")
    if not text:
        raise ImpactError("impact value must not be empty")
    return text.encode("utf-8")


__all__ = ["ImpactContext", "ImpactError", "ImpactHasher"]
