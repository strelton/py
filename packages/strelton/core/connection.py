import hashlib
import os
import re
import urllib.parse
from collections.abc import Mapping, Sequence
from enum import Enum
from typing import Any, Optional

DEFAULT_ALLOWED_HOSTS = (
    "strelton.io",
    "*.strelton.io",
    "localhost",
    "127.0.0.1",
    "::1",
)
_KEY_PATTERN = re.compile(r"^(bra_(?:pub|live|test|pat|sa))_([A-Za-z0-9_-]+)$")
_SCHEMES = {"strelton", "http", "https"}


class ConnectionConfigError(ValueError):
    pass


class MissingConfigurationError(ConnectionConfigError):
    pass


class InvalidKeyError(ConnectionConfigError):
    pass


class UnknownHostError(ConnectionConfigError):
    pass


class KeyKind(str, Enum):
    PUBLIC = "pub"
    LIVE = "live"
    TEST = "test"
    PAT = "pat"
    SERVICE_ACCOUNT = "sa"


_KIND_BY_PREFIX = {
    "bra_pub": KeyKind.PUBLIC,
    "bra_live": KeyKind.LIVE,
    "bra_test": KeyKind.TEST,
    "bra_pat": KeyKind.PAT,
    "bra_sa": KeyKind.SERVICE_ACCOUNT,
}


def key_fingerprint(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


class Connection:
    __slots__ = (
        "_key",
        "_kind",
        "endpoint",
        "environment",
        "origin",
        "project",
        "region",
        "release",
        "warnings",
    )

    def __init__(
        self,
        key: str,
        kind: KeyKind,
        origin: str,
        project: str,
        environment: str = "production",
        region: str = "",
        release: str = "",
        endpoint: str = "",
        warnings: tuple[str, ...] = (),
    ) -> None:
        self._key = key
        self._kind = kind
        self.origin = origin
        self.project = project
        self.environment = environment
        self.region = region
        self.release = release
        self.endpoint = endpoint
        self.warnings = warnings

    @property
    def key(self) -> str:
        return self._key

    @property
    def kind(self) -> KeyKind:
        return self._kind

    @property
    def key_prefix(self) -> str:
        return f"bra_{self._kind.value}_"

    @property
    def envelope_url(self) -> str:
        if self.endpoint:
            return self.endpoint
        return f"{self.origin}/api/{self.project}/envelope"

    def redacted(self) -> dict[str, Any]:
        return {
            "kind": self._kind.value,
            "origin": self.origin,
            "project": self.project,
            "environment": self.environment,
            "region": self.region,
            "release": self.release,
            "key_prefix": self.key_prefix,
            "key_fingerprint": key_fingerprint(self._key),
            "warnings": list(self.warnings),
        }

    def __repr__(self) -> str:
        return (
            f"Connection(kind={self._kind.value!r}, origin={self.origin!r}, "
            f"project={self.project!r}, environment={self.environment!r}, "
            f"key={self.key_prefix}...{key_fingerprint(self._key)})"
        )


def _first(query: dict[str, list[str]], name: str) -> str:
    values = query.get(name)
    return values[0] if values else ""


def _host_allowed(host: str, allowed_hosts: Sequence[str]) -> bool:
    for pattern in allowed_hosts:
        candidate = pattern.lower()
        if candidate == host:
            return True
        if candidate.startswith("*.") and host.endswith(candidate[1:]):
            return True
    return False


def _host_for_url(host: str) -> str:
    return f"[{host}]" if ":" in host else host


def _replace_netloc(dsn: str, key: Optional[str], project: Optional[str]) -> str:
    parsed = urllib.parse.urlsplit(dsn)
    netloc = parsed.netloc
    if key:
        try:
            port = parsed.port
        except ValueError as exc:
            raise ConnectionConfigError(
                "connection string has an invalid port"
            ) from exc
        host = _host_for_url(parsed.hostname or "")
        netloc = f"{key}@{host}"
        if port:
            netloc += f":{port}"
    path = parsed.path
    if project:
        path = f"/{project}"
    return urllib.parse.urlunsplit(
        (parsed.scheme, netloc, path, parsed.query, parsed.fragment)
    )


def parse_connection(
    dsn: str,
    *,
    allowed_hosts: Sequence[str] = DEFAULT_ALLOWED_HOSTS,
    environment: Optional[str] = None,
    region: Optional[str] = None,
    release: Optional[str] = None,
) -> Connection:
    if not dsn:
        raise MissingConfigurationError("STRELTON_DSN is empty")
    parsed = urllib.parse.urlsplit(dsn)
    if parsed.scheme not in _SCHEMES:
        raise ConnectionConfigError(f"unsupported scheme {parsed.scheme!r}")
    if not parsed.hostname:
        raise ConnectionConfigError("connection string must include a host")
    if parsed.username is None:
        raise InvalidKeyError("connection string must include a key")
    key = urllib.parse.unquote(parsed.username)
    match = _KEY_PATTERN.match(key)
    if match is None:
        raise InvalidKeyError(
            "key must start with bra_pub_, bra_live_, bra_test_, bra_pat_ or bra_sa_"
        )
    kind = _KIND_BY_PREFIX[match.group(1)]
    if kind in {KeyKind.PAT, KeyKind.SERVICE_ACCOUNT}:
        raise InvalidKeyError(
            "personal and service-account tokens are not runtime ingest keys"
        )
    warnings: list[str] = []
    if kind is KeyKind.PUBLIC:
        warnings.append(
            "public keys are for browsers; server processes should use "
            "bra_live_ or bra_test_"
        )
    host = parsed.hostname.lower()
    if not _host_allowed(host, allowed_hosts):
        raise UnknownHostError(f"host {host!r} is not allowlisted")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ConnectionConfigError("connection string has an invalid port") from exc
    project = parsed.path.strip("/").split("/")[0] if parsed.path.strip("/") else ""
    if not project:
        raise MissingConfigurationError("connection string must include a project")
    query = urllib.parse.parse_qs(parsed.query)
    environment = environment or _first(query, "environment") or "production"
    region = region or _first(query, "region")
    release = release or _first(query, "release")
    scheme = "https" if parsed.scheme == "strelton" else parsed.scheme
    origin = f"{scheme}://{_host_for_url(host)}"
    if port:
        origin += f":{port}"
    return Connection(
        key=key,
        kind=kind,
        origin=origin,
        project=project,
        environment=environment,
        region=region,
        release=release,
        warnings=tuple(warnings),
    )


def from_environment(
    env: Optional[Mapping[str, str]] = None,
    *,
    allowed_hosts: Sequence[str] = DEFAULT_ALLOWED_HOSTS,
) -> Connection:
    values = dict(os.environ if env is None else env)
    dsn = values.get("STRELTON_DSN", "")
    key = values.get("STRELTON_KEY", "")
    project = values.get("STRELTON_PROJECT", "")
    endpoint = values.get("STRELTON_ENDPOINT", "")
    if not dsn:
        if not key:
            raise MissingConfigurationError("STRELTON_DSN or STRELTON_KEY is required")
        if not endpoint:
            raise MissingConfigurationError(
                "STRELTON_ENDPOINT is required with STRELTON_KEY"
            )
        if not project:
            raise MissingConfigurationError(
                "STRELTON_PROJECT is required with STRELTON_KEY"
            )
        parsed_endpoint = urllib.parse.urlsplit(endpoint)
        if parsed_endpoint.scheme not in _SCHEMES or not parsed_endpoint.hostname:
            raise ConnectionConfigError("STRELTON_ENDPOINT must be an absolute URL")
        try:
            port = parsed_endpoint.port
        except ValueError as exc:
            raise ConnectionConfigError(
                "STRELTON_ENDPOINT has an invalid port"
            ) from exc
        netloc = f"{key}@{_host_for_url(parsed_endpoint.hostname)}"
        if port:
            netloc += f":{port}"
        dsn = urllib.parse.urlunsplit(
            (parsed_endpoint.scheme, netloc, f"/{project}", "", "")
        )
    if key:
        dsn = _replace_netloc(dsn, key, None)
    if project:
        dsn = _replace_netloc(dsn, None, project)
    connection = parse_connection(
        dsn,
        allowed_hosts=allowed_hosts,
        environment=values.get("STRELTON_ENVIRONMENT") or None,
        region=values.get("STRELTON_REGION") or None,
        release=values.get("STRELTON_RELEASE") or None,
    )
    if endpoint:
        connection.endpoint = endpoint
    return connection


__all__ = [
    "DEFAULT_ALLOWED_HOSTS",
    "Connection",
    "ConnectionConfigError",
    "InvalidKeyError",
    "KeyKind",
    "MissingConfigurationError",
    "UnknownHostError",
    "from_environment",
    "key_fingerprint",
    "parse_connection",
]
