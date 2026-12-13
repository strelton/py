import re
from collections import Counter
from dataclasses import dataclass
from typing import Any, Callable, Optional

_SQL_PATTERNS = (
    ("union_select", re.compile(r"(?i)\bunion\b[\s\S]{0,64}\bselect\b")),
    ("tautology", re.compile(r"(?i)(\bor\b|\band\b)\s+['\"]?\d+['\"]?\s*=\s*['\"]?\d+")),
    ("time_delay", re.compile(r"(?i)\b(sleep|pg_sleep|benchmark)\s*\(")),
    ("information_schema", re.compile(r"(?i)\binformation_schema\b")),
    ("stacked_query", re.compile(r"(?i);\s*(drop|delete|update|insert|alter)\b")),
    ("comment_terminator", re.compile(r"(?i)(--|#|/\*)")),
)
_SSRF_PATTERNS = (
    (
        "metadata",
        re.compile(
            r"(?i)(169\.254\.169\.254|metadata\.google\.internal|100\.100\.100\.200)"
        ),
    ),
    ("loopback", re.compile(r"(?i)(127\.0\.0\.1|localhost|0\.0\.0\.0|\[::1\])")),
    (
        "private_network",
        re.compile(
            r"(?i)(10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})"
        ),
    ),
    ("dangerous_scheme", re.compile(r"(?i)^(file|gopher|dict|ftp|ldap|jar):")),
    ("userinfo", re.compile(r"(?i)https?://[^/\s@]+@")),
)
_KINDS = frozenset({"sql_injection", "ssrf"})


@dataclass(frozen=True)
class ThreatSignal:
    kind: str
    route: str
    method: str
    patterns: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "route": self.route,
            "method": self.method,
            "patterns": list(self.patterns),
        }


class ThreatSignalMonitor:
    def __init__(
        self,
        *,
        enabled: bool = False,
        max_routes: int = 200,
        handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    ) -> None:
        if max_routes < 1:
            raise ValueError("max_routes must be positive")
        self.enabled = bool(enabled)
        self.max_routes = int(max_routes)
        self.handler = handler
        self._counts: Counter[tuple[str, str]] = Counter()
        self._routes: Counter[str] = Counter()
        self._methods: Counter[str] = Counter()
        self._route_names: set[str] = set()

    def enable(self) -> None:
        self.enabled = True

    def disable(self) -> None:
        self.enabled = False

    def inspect_sql(
        self,
        statement: str,
        *,
        route: str = "",
        method: str = "",
    ) -> Optional[ThreatSignal]:
        return self._inspect("sql_injection", statement, _SQL_PATTERNS, route, method)

    def inspect_url(
        self,
        url: str,
        *,
        route: str = "",
        method: str = "",
    ) -> Optional[ThreatSignal]:
        return self._inspect("ssrf", url, _SSRF_PATTERNS, route, method)

    def summary(self) -> dict[str, Any]:
        patterns: dict[str, dict[str, int]] = {}
        for (kind, pattern), count in self._counts.items():
            patterns.setdefault(kind, {})[pattern] = count
        totals = {kind: sum(patterns.get(kind, {}).values()) for kind in _KINDS}
        return {
            "enabled": self.enabled,
            "signals": sum(totals.values()),
            "totals": totals,
            "patterns": patterns,
            "routes": dict(self._routes),
            "methods": dict(self._methods),
            "max_routes": self.max_routes,
        }

    def event(self) -> dict[str, Any]:
        event = {"type": "threat_signals", **self.summary()}
        if self.handler is not None:
            self.handler(event)
        return event

    def reset(self) -> None:
        self._counts.clear()
        self._routes.clear()
        self._methods.clear()
        self._route_names.clear()

    def _inspect(
        self,
        kind: str,
        value: str,
        patterns: tuple[tuple[str, re.Pattern[str]], ...],
        route: str,
        method: str,
    ) -> Optional[ThreatSignal]:
        if not self.enabled or not isinstance(value, str) or not value:
            return None
        matched = tuple(name for name, pattern in patterns if pattern.search(value))
        if not matched:
            return None
        for name in matched:
            self._counts[(kind, name)] += 1
        route_name = self._route(route)
        method_name = _method(method)
        self._routes[route_name] += 1
        self._methods[method_name] += 1
        signal = ThreatSignal(kind, route_name, method_name, matched)
        if self.handler is not None:
            self.handler({"type": "threat_signal", **signal.as_dict()})
        return signal

    def _route(self, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            return "__unknown__"
        name = value.strip()[:128]
        if name not in self._route_names and len(self._route_names) >= self.max_routes:
            return "__other__"
        self._route_names.add(name)
        return name


def _method(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        return "__unknown__"
    return value.strip().upper()[:16]


__all__ = [
    "ThreatSignal",
    "ThreatSignalMonitor",
]
