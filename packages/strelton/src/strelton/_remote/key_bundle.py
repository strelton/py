import base64
import json
import math
import time
from dataclasses import dataclass
from typing import Any, Optional

from .ed25519 import verify

_MAX_DOCUMENT = 65536
_MAX_KEYS = 64
_MAX_KID = 128
_STATUSES = frozenset({"active", "retired", "revoked"})
_FIELDS = frozenset({"kid", "public_key", "not_before", "not_after", "status"})


@dataclass(frozen=True)
class KeyRecord:
    kid: str
    public_key: bytes
    not_before: float = 0.0
    not_after: Optional[float] = None
    status: str = "active"

    def usable(self, now: Optional[float] = None) -> bool:
        current = time.time() if now is None else now
        if self.status not in {"active", "retired"}:
            return False
        if current < self.not_before:
            return False
        return self.not_after is None or current < self.not_after

    def verify(self, signature: Any, message: Any) -> bool:
        return verify(self.public_key, signature, message)


@dataclass(frozen=True)
class KeyBundle:
    version: int
    keys: tuple[KeyRecord, ...]

    def key(self, kid: str) -> KeyRecord:
        for record in self.keys:
            if record.kid == kid:
                return record
        raise KeyError(kid)

    def active_keys(self, now: Optional[float] = None) -> tuple[KeyRecord, ...]:
        current = time.time() if now is None else now
        return tuple(
            record
            for record in self.keys
            if record.status == "active" and record.usable(current)
        )

    def verify(
        self,
        kid: str,
        signature: Any,
        message: Any,
        now: Optional[float] = None,
    ) -> bool:
        try:
            record = self.key(kid)
        except KeyError:
            return False
        return record.usable(now) and record.verify(signature, message)


def load_key_bundle(
    document: Any,
    signature: Any,
    root_key: Any,
    now: Optional[float] = None,
) -> KeyBundle:
    raw = _document_bytes(document)
    if len(raw) > _MAX_DOCUMENT:
        raise ValueError("key bundle document is too large")
    if not verify(root_key, signature, raw):
        raise ValueError("invalid key bundle signature")
    try:
        payload = json.loads(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError("key bundle is not valid JSON") from exc
    if not isinstance(payload, dict):
        raise ValueError("key bundle must be an object")
    version = payload.get("version")
    if type(version) is not int or version < 1:
        raise ValueError("key bundle version must be a positive integer")
    entries = payload.get("keys")
    if not isinstance(entries, list) or not 1 <= len(entries) <= _MAX_KEYS:
        raise ValueError("key bundle keys must be a non-empty bounded list")
    records: list[KeyRecord] = []
    seen: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict) or not set(entry) <= _FIELDS:
            raise ValueError("key bundle entry has an invalid shape")
        kid = entry.get("kid")
        if not isinstance(kid, str) or not 1 <= len(kid.strip()) <= _MAX_KID:
            raise ValueError("key id is invalid")
        kid = kid.strip()
        if kid in seen:
            raise ValueError("duplicate key id")
        seen.add(kid)
        public_key = _public_key_bytes(entry.get("public_key"))
        not_before = _timestamp(entry.get("not_before", 0.0), "not_before")
        raw_not_after = entry.get("not_after")
        not_after = (
            None
            if raw_not_after is None
            else _timestamp(raw_not_after, "not_after")
        )
        if not_after is not None and not_after <= not_before:
            raise ValueError("key validity window is empty")
        status = entry.get("status", "active")
        if not isinstance(status, str) or status not in _STATUSES:
            raise ValueError("key status is invalid")
        records.append(
            KeyRecord(kid, public_key, not_before, not_after, status)
        )
    return KeyBundle(version, tuple(records))


def _document_bytes(document: Any) -> bytes:
    if isinstance(document, str):
        return document.encode("utf-8")
    if isinstance(document, (bytes, bytearray, memoryview)):
        return bytes(document)
    raise ValueError("key bundle document must be bytes or text")


def _public_key_bytes(value: Any) -> bytes:
    if isinstance(value, str):
        text = value.strip()
        try:
            raw = bytes.fromhex(text)
        except ValueError:
            try:
                raw = base64.b64decode(text, validate=True)
            except Exception as exc:
                raise ValueError("public key is not hex or base64") from exc
    elif isinstance(value, (bytes, bytearray, memoryview)):
        raw = bytes(value)
    else:
        raise ValueError("public key must be bytes or text")
    if len(raw) != 32:
        raise ValueError("public key must be 32 bytes")
    return raw


def _timestamp(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a number")
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{field} must be finite and non-negative")
    return number


__all__ = ["KeyBundle", "KeyRecord", "load_key_bundle"]
