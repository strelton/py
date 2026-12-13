import hashlib
import json
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional

from strelton._remote import KeyBundle

_MAX_DOCUMENT = 65536
_MAX_CLOCK_SKEW = 300.0
_SETTINGS = frozenset(
    {
        "sample_rate",
        "traces_sample_rate",
        "replays_sample_rate",
        "environment",
        "release",
        "debug",
        "max_breadcrumbs",
        "sampling",
    }
)
_SAMPLING = frozenset({"errors", "traces", "sessions"})
_RATES = frozenset({"sample_rate", "traces_sample_rate", "replays_sample_rate"})


class RemoteConfigError(ValueError):
    pass


@dataclass(frozen=True)
class RemoteConfig:
    version: int
    issued_at: float
    expires_at: float
    settings: dict[str, Any]
    sampling: dict[str, float]

    def expired(self, now: Optional[float] = None) -> bool:
        current = time.time() if now is None else now
        return current >= self.expires_at

    def get(self, key: str, default: Any = None) -> Any:
        return self.settings.get(key, default)

    def sampling_rate(self, kind: str = "errors") -> float:
        if kind in self.sampling:
            return self.sampling[kind]
        key = f"{kind}_sample_rate"
        value = self.settings.get(key)
        return float(value) if isinstance(value, (int, float)) else 0.0

    def should_sample(self, identifier: str, kind: str = "traces") -> bool:
        rate = self.sampling_rate(kind)
        if rate >= 1.0:
            return True
        if rate <= 0.0:
            return False
        try:
            bucket = int(identifier[:16], 16) % 10000
        except ValueError:
            bucket = int.from_bytes(
                hashlib.sha256(identifier.encode("utf-8")).digest()[:8], "big"
            ) % 10000
        return bucket < int(rate * 10000)


class SignedConfigClient:
    def __init__(
        self,
        url: str,
        key_bundle: KeyBundle,
        *,
        timeout: float = 5.0,
        cache_dir: Optional[str] = None,
        max_bytes: int = _MAX_DOCUMENT,
        fetcher: Optional[Callable[[str], Any]] = None,
    ) -> None:
        self.url = url
        self.key_bundle = key_bundle
        self.timeout = timeout
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.max_bytes = max_bytes
        self._fetcher = fetcher
        self._cached: Optional[RemoteConfig] = None
        self._cached_envelope: Optional[dict[str, Any]] = None

    @property
    def cached(self) -> Optional[RemoteConfig]:
        return self._cached

    def fetch(
        self,
        *,
        now: Optional[float] = None,
        force: bool = False,
    ) -> RemoteConfig:
        current = time.time() if now is None else float(now)
        if not force:
            cached = self._cached or self._load_cache(current)
            if cached is not None and not cached.expired(current):
                self._cached = cached
                return cached
        raw = self._download()
        envelope = _parse_envelope(raw)
        config = self._verify(envelope, current)
        if self._cached is not None and config.version < self._cached.version:
            raise RemoteConfigError("remote config version moved backwards")
        self._cached = config
        self._cached_envelope = envelope
        self._save_cache(envelope)
        return config

    def refresh(self, *, now: Optional[float] = None) -> RemoteConfig:
        return self.fetch(now=now, force=True)

    def _download(self) -> bytes:
        try:
            if self._fetcher is not None:
                data = self._fetcher(self.url)
            else:
                request = urllib.request.Request(
                    self.url,
                    headers={"Accept": "application/json"},
                )
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    data = response.read(self.max_bytes + 1)
        except RemoteConfigError:
            raise
        except Exception as exc:
            raise RemoteConfigError("remote config fetch failed") from exc
        if isinstance(data, str):
            data = data.encode("utf-8")
        if not isinstance(data, (bytes, bytearray)):
            raise RemoteConfigError("remote config response must be bytes")
        raw = bytes(data)
        if len(raw) > self.max_bytes:
            raise RemoteConfigError("remote config document is too large")
        return raw

    def _verify(self, envelope: dict[str, Any], now: float) -> RemoteConfig:
        payload = envelope.get("payload")
        signature = envelope.get("signature")
        kid = envelope.get("kid")
        if not isinstance(payload, dict):
            raise RemoteConfigError("remote config payload must be an object")
        if not isinstance(signature, str) or not signature:
            raise RemoteConfigError("remote config signature is required")
        if not isinstance(kid, str) or not kid:
            raise RemoteConfigError("remote config key id is required")
        message = _canonical(payload)
        if not self.key_bundle.verify(kid, signature, message, now):
            raise RemoteConfigError("remote config signature is invalid")
        return _validate_payload(payload, now)

    def _load_cache(self, now: float) -> Optional[RemoteConfig]:
        if self.cache_dir is None:
            return None
        path = self.cache_dir / "remote-config.json"
        try:
            raw = path.read_bytes()
        except OSError:
            return None
        if len(raw) > self.max_bytes:
            return None
        try:
            envelope = _parse_envelope(raw)
            config = self._verify(envelope, now)
        except RemoteConfigError:
            return None
        if config.expired(now):
            return None
        self._cached_envelope = envelope
        return config

    def _save_cache(self, envelope: dict[str, Any]) -> None:
        if self.cache_dir is None:
            return
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        path = self.cache_dir / "remote-config.json"
        temporary = path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(envelope, sort_keys=True),
            encoding="utf-8",
        )
        temporary.replace(path)


def _parse_envelope(raw: Any) -> dict[str, Any]:
    if isinstance(raw, (bytes, bytearray)):
        try:
            raw = bytes(raw).decode("utf-8")
        except UnicodeDecodeError as exc:
            raise RemoteConfigError("remote config is not UTF-8") from exc
    try:
        envelope = json.loads(raw)
    except (TypeError, ValueError) as exc:
        raise RemoteConfigError("remote config is not valid JSON") from exc
    if not isinstance(envelope, dict):
        raise RemoteConfigError("remote config envelope must be an object")
    return envelope


def _canonical(payload: dict[str, Any]) -> bytes:
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def _validate_payload(payload: dict[str, Any], now: float) -> RemoteConfig:
    if set(payload) - {
        "version",
        "issued_at",
        "expires_at",
        "settings",
        "sampling",
    }:
        raise RemoteConfigError("remote config has unknown fields")
    version = payload.get("version")
    issued_at = payload.get("issued_at")
    expires_at = payload.get("expires_at")
    if type(version) is not int or version < 1:
        raise RemoteConfigError("remote config version must be positive")
    if not isinstance(issued_at, (int, float)) or isinstance(issued_at, bool):
        raise RemoteConfigError("remote config issued_at must be a number")
    if not isinstance(expires_at, (int, float)) or isinstance(expires_at, bool):
        raise RemoteConfigError("remote config expires_at must be a number")
    if expires_at <= issued_at:
        raise RemoteConfigError("remote config expiry must follow issue time")
    if issued_at > now + _MAX_CLOCK_SKEW:
        raise RemoteConfigError("remote config is issued in the future")
    if expires_at <= now:
        raise RemoteConfigError("remote config has expired")
    settings = payload.get("settings", {})
    if not isinstance(settings, dict) or set(settings) - _SETTINGS:
        raise RemoteConfigError("remote config settings are not allowlisted")
    cleaned: dict[str, Any] = {}
    for key, value in settings.items():
        if key in _RATES:
            cleaned[key] = _rate(value)
        elif key == "environment" or key == "release":
            cleaned[key] = _text(value)
        elif key == "debug":
            if not isinstance(value, bool):
                raise RemoteConfigError("debug must be a boolean")
            cleaned[key] = value
        elif key == "max_breadcrumbs":
            if type(value) is not int or not 0 <= value <= 1000:
                raise RemoteConfigError("max_breadcrumbs is out of range")
            cleaned[key] = value
        elif key == "sampling":
            cleaned[key] = _sampling(value)
    sampling = _sampling(payload.get("sampling", {}))
    sampling.update(cleaned.get("sampling", {}))
    return RemoteConfig(
        version=version,
        issued_at=float(issued_at),
        expires_at=float(expires_at),
        settings=cleaned,
        sampling=sampling,
    )


def _rate(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RemoteConfigError("sample rate must be a number")
    rate = float(value)
    if not 0.0 <= rate <= 1.0:
        raise RemoteConfigError("sample rate must be between zero and one")
    return rate


def _text(value: Any) -> str:
    if not isinstance(value, str) or not value or len(value) > 200:
        raise RemoteConfigError("remote config text is invalid")
    return value


def _sampling(value: Any) -> dict[str, float]:
    if not isinstance(value, dict) or set(value) - _SAMPLING:
        raise RemoteConfigError("sampling keys are not allowlisted")
    return {str(key): _rate(rate) for key, rate in value.items()}


__all__ = ["RemoteConfig", "RemoteConfigError", "SignedConfigClient"]
