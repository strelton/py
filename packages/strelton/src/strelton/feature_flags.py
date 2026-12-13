import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, field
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
]
