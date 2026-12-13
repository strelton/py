from __future__ import annotations

import hashlib
import json
import os
import urllib.error
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional


class FeatureFlagError(ValueError):
    pass


@dataclass(frozen=True)
class FeatureContext:
    user_hash: Optional[str] = None
    tenant_hash: Optional[str] = None
    session_hash: Optional[str] = None
    attributes: Mapping[str, Any] = field(default_factory=dict)

    def identity(self) -> str:
        for value in (
            self.user_hash,
            self.tenant_hash,
            self.session_hash,
            self.attributes.get("targeting_key"),
        ):
            if value is not None and str(value):
                return str(value)
        return ""

    def as_dict(self) -> dict[str, Any]:
        values = {
            "user_hash": self.user_hash,
            "tenant_hash": self.tenant_hash,
            "session_hash": self.session_hash,
        }
        result: dict[str, Any] = {
            key: value for key, value in values.items() if value
        }
        if self.attributes:
            result["attributes"] = dict(self.attributes)
        return result


@dataclass(frozen=True)
class FeatureFlag:
    key: str
    variants: Mapping[str, Any]
    default_variant: str
    rollout: float = 1.0
    enabled: bool = True

    def __post_init__(self) -> None:
        if not self.key or not isinstance(self.key, str):
            raise FeatureFlagError("flag key must be non-empty text")
        if not isinstance(self.variants, Mapping) or not self.variants:
            raise FeatureFlagError("flag variants must be a non-empty mapping")
        if self.default_variant not in self.variants:
            raise FeatureFlagError("default variant must exist")
        if isinstance(self.rollout, bool):
            raise FeatureFlagError("rollout must be between zero and one")
        try:
            rollout = float(self.rollout)
        except (TypeError, ValueError) as exc:
            raise FeatureFlagError("rollout must be between zero and one") from exc
        if not 0.0 <= rollout <= 1.0:
            raise FeatureFlagError("rollout must be between zero and one")
        object.__setattr__(self, "rollout", rollout)


@dataclass(frozen=True)
class FlagEvaluation:
    key: str
    value: Any
    variant: str
    reason: str


class RemoteFlagProvider:
    def __init__(
        self,
        url: str,
        *,
        token: str = "",
        timeout: float = 5.0,
        cache_path: str = "",
    ) -> None:
        if not url:
            raise FeatureFlagError("flag provider needs a URL")
        self.url = url
        self.token = token
        self.timeout = timeout
        self.cache_path = cache_path
        self._etag = ""
        self._flags: dict[str, FeatureFlag] = {}
        if cache_path:
            self._load_cache()

    def cached(self) -> dict[str, FeatureFlag]:
        return dict(self._flags)

    def fetch(self) -> dict[str, FeatureFlag]:
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if self._etag:
            headers["If-None-Match"] = self._etag
        request = urllib.request.Request(self.url, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read(1024 * 1024 + 1)
                etag = response.headers.get("ETag", "")
        except urllib.error.HTTPError as exc:
            if exc.code == 304 and self._flags:
                return dict(self._flags)
            raise FeatureFlagError(f"flag provider returned {exc.code}") from exc
        except OSError as exc:
            raise FeatureFlagError("flag provider is unreachable") from exc
        if len(raw) > 1024 * 1024:
            raise FeatureFlagError("flag payload is too large")
        try:
            payload = json.loads(raw)
        except ValueError as exc:
            raise FeatureFlagError("flag payload is not JSON") from exc
        flags = _parse_flags(payload)
        self._flags = flags
        self._etag = etag
        if self.cache_path:
            self._write_cache(raw)
        return dict(flags)

    def _load_cache(self) -> None:
        path = Path(self.cache_path)
        if not path.is_file():
            return
        try:
            self._flags = _parse_flags(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError, FeatureFlagError):
            self._flags = {}

    def _write_cache(self, raw: bytes) -> None:
        path = Path(self.cache_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        os.chmod(path, 0o600)


class FeatureFlagClient:
    def __init__(
        self,
        flags: Mapping[str, FeatureFlag] | list[FeatureFlag],
        *,
        salt: str = "",
    ) -> None:
        items = flags.values() if isinstance(flags, Mapping) else flags
        self._flags = {flag.key: flag for flag in items}
        self.salt = salt

    def refresh(self, provider: RemoteFlagProvider) -> int:
        self._flags = provider.fetch()
        return len(self._flags)

    def evaluate(
        self,
        key: str,
        context: Optional[FeatureContext] = None,
        default: Any = None,
    ) -> FlagEvaluation:
        flag = self._flags.get(key)
        if flag is None:
            return FlagEvaluation(key, default, "default", "missing")
        if not flag.enabled:
            return self._default(flag, "disabled")
        identity = context.identity() if context is not None else ""
        if not identity:
            return self._default(flag, "no-context")
        if _bucket("rollout", key, identity, self.salt) >= int(flag.rollout * 10000):
            return self._default(flag, "rollout")
        names = sorted(flag.variants)
        index = _bucket("variant", key, identity, self.salt) % len(names)
        variant = names[index]
        return FlagEvaluation(
            key,
            flag.variants[variant],
            variant,
            "targeted",
        )

    def boolean(
        self,
        key: str,
        context: Optional[FeatureContext] = None,
        default: bool = False,
    ) -> bool:
        value = self.evaluate(key, context, default).value
        return value if isinstance(value, bool) else default

    def string(
        self,
        key: str,
        context: Optional[FeatureContext] = None,
        default: str = "",
    ) -> str:
        value = self.evaluate(key, context, default).value
        return value if isinstance(value, str) else default

    def object(
        self,
        key: str,
        context: Optional[FeatureContext] = None,
        default: Any = None,
    ) -> Any:
        return self.evaluate(key, context, default).value

    def resolve_boolean_value(
        self,
        flag_key: str,
        default_value: bool,
        evaluation_context: Any = None,
    ) -> bool:
        return self.boolean(flag_key, _context(evaluation_context), default_value)

    def resolve_string_value(
        self,
        flag_key: str,
        default_value: str,
        evaluation_context: Any = None,
    ) -> str:
        return self.string(flag_key, _context(evaluation_context), default_value)

    def resolve_object_value(
        self,
        flag_key: str,
        default_value: Any,
        evaluation_context: Any = None,
    ) -> Any:
        return self.object(flag_key, _context(evaluation_context), default_value)

    def get_metadata(self) -> dict[str, str]:
        return {"name": "strelton-feature-flags"}

    def _default(self, flag: FeatureFlag, reason: str) -> FlagEvaluation:
        return FlagEvaluation(
            flag.key,
            flag.variants[flag.default_variant],
            flag.default_variant,
            reason,
        )


class ProviderFlagAdapter:
    def __init__(self, provider: Any, *, name: str = "provider") -> None:
        self.provider = provider
        self.name = name

    def evaluate(
        self,
        key: str,
        context: Optional[FeatureContext] = None,
        default: Any = None,
    ) -> FlagEvaluation:
        values = context.as_dict() if context is not None else {}
        if hasattr(self.provider, "variation"):
            value = self.provider.variation(key, values, default)
        elif hasattr(self.provider, "get_variation"):
            value = self.provider.get_variation(key, values, default)
        elif hasattr(self.provider, "is_enabled"):
            value = self.provider.is_enabled(key, values, default)
        else:
            raise FeatureFlagError("provider has no supported evaluation method")
        return FlagEvaluation(key, value, "provider", "provider")

    def boolean(
        self,
        key: str,
        context: Optional[FeatureContext] = None,
        default: bool = False,
    ) -> bool:
        value = self.evaluate(key, context, default).value
        return value if isinstance(value, bool) else default

    def string(
        self,
        key: str,
        context: Optional[FeatureContext] = None,
        default: str = "",
    ) -> str:
        value = self.evaluate(key, context, default).value
        return value if isinstance(value, str) else default

    def get_metadata(self) -> dict[str, str]:
        return {"name": f"strelton-{self.name}-adapter"}


def record_flag_change(
    key: str,
    previous: Any,
    current: Any,
    *,
    source: str = "",
) -> bool:
    from strelton.core.breadcrumbs import add_breadcrumb
    from strelton.core.safe_value import sanitize

    return add_breadcrumb(
        "feature_flag",
        str(key),
        level="info",
        data={
            "previous": sanitize(previous),
            "current": sanitize(current),
            "source": str(source)[:200],
        },
    )


def _parse_flags(payload: Any) -> dict[str, FeatureFlag]:
    if isinstance(payload, dict):
        items = payload.get("flags", payload)
        if isinstance(items, Mapping):
            items = [
                {"key": key, **value}
                for key, value in items.items()
                if isinstance(value, Mapping)
            ]
    elif isinstance(payload, list):
        items = payload
    else:
        raise FeatureFlagError("flag payload must contain a flags list")
    if not isinstance(items, list):
        raise FeatureFlagError("flag payload must contain a flags list")
    flags: dict[str, FeatureFlag] = {}
    for item in items:
        if not isinstance(item, Mapping):
            raise FeatureFlagError("each flag must be an object")
        key = item.get("key") or item.get("flagKey")
        variants = item.get("variants")
        default = item.get("default_variant") or item.get("defaultVariant")
        if isinstance(variants, list):
            variants = {str(value): value for value in variants}
        if not key or not isinstance(variants, Mapping) or not default:
            raise FeatureFlagError("each flag needs a key, variants and default")
        flags[str(key)] = FeatureFlag(
            str(key),
            variants,
            str(default),
            rollout=item.get("rollout", 1.0),
            enabled=bool(item.get("enabled", True)),
        )
    return flags


def _context(value: Any) -> Optional[FeatureContext]:
    if value is None or isinstance(value, FeatureContext):
        return value
    if isinstance(value, Mapping):
        return FeatureContext(
            user_hash=value.get("user_hash") or value.get("targeting_key"),
            tenant_hash=value.get("tenant_hash"),
            session_hash=value.get("session_hash"),
            attributes=value.get("attributes", {}),
        )
    raise FeatureFlagError("evaluation context must be a feature context or mapping")


def _bucket(namespace: str, key: str, identity: str, salt: str) -> int:
    message = f"{salt}\0{namespace}\0{key}\0{identity}".encode()
    digest = hashlib.sha256(message).digest()
    return int.from_bytes(digest[:8], "big") % 10000


__all__ = [
    "FeatureContext",
    "FeatureFlag",
    "FeatureFlagClient",
    "FeatureFlagError",
    "FlagEvaluation",
    "ProviderFlagAdapter",
    "RemoteFlagProvider",
    "record_flag_change",
]
