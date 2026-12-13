import json
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Optional

from strelton import __version__

_FETCH = Callable[[str, dict[str, Any]], Any]


@dataclass(frozen=True)
class ConstrainedRuntime:
    name: str
    platform: str
    threads: bool = False
    sockets: bool = False
    subprocess: bool = False
    filesystem: bool = False
    delivery: str = "fetch"

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "platform": self.platform,
            "threads": self.threads,
            "sockets": self.sockets,
            "subprocess": self.subprocess,
            "filesystem": self.filesystem,
            "delivery": self.delivery,
        }


def detect_constrained_runtime(
    env: Optional[Mapping[str, str]] = None,
    *,
    modules: Optional[list[str]] = None,
    platform: Optional[str] = None,
) -> Optional[ConstrainedRuntime]:
    values = dict(env or {})
    loaded = modules if modules is not None else list(sys.modules)
    current = platform if platform is not None else sys.platform
    if _has(values, "CF_WORKER", "CLOUDFLARE_WORKER", "CLOUDFLARE_PYTHON_WORKERS"):
        return ConstrainedRuntime("cloudflare-workers", "emscripten")
    if _module_loaded(loaded, "workers"):
        return ConstrainedRuntime("cloudflare-workers", "emscripten")
    if current == "emscripten" or _module_loaded(loaded, "pyodide"):
        return ConstrainedRuntime("pyodide", "emscripten")
    return None


class FetchTransport:
    def __init__(
        self,
        endpoint: str,
        fetch: _FETCH,
        *,
        headers: Optional[Mapping[str, str]] = None,
        max_body: int = 1024 * 1024,
        max_retries: int = 0,
    ) -> None:
        if not isinstance(endpoint, str) or not endpoint.strip():
            raise ValueError("endpoint is required")
        if not callable(fetch):
            raise ValueError("fetch must be callable")
        if type(max_body) is not int or max_body < 1:
            raise ValueError("max_body must be positive")
        if type(max_retries) is not int or max_retries < 0:
            raise ValueError("max_retries must be zero or greater")
        self.endpoint = endpoint.strip()
        self.fetch = fetch
        self.headers = dict(headers or {})
        self.max_body = max_body
        self.max_retries = max_retries
        self._sent = 0
        self._failed = 0
        self._dropped = 0

    def send(self, event: dict[str, Any], priority: Any = None) -> bool:
        try:
            body = json.dumps(event, separators=(",", ":"))
        except Exception:
            self._dropped += 1
            return False
        if len(body.encode("utf-8")) > self.max_body:
            self._dropped += 1
            return False
        headers = {
            "Content-Type": "application/json",
            "User-Agent": f"strelton-python/{__version__}",
            "X-Strelton-Wire": "2",
        }
        headers.update(self.headers)
        options = {"method": "POST", "headers": headers, "body": body}
        for _ in range(self.max_retries + 1):
            try:
                response = self.fetch(self.endpoint, options)
            except Exception:
                continue
            if _ok(response):
                self._sent += 1
                return True
        self._failed += 1
        return False

    def flush(self, timeout: Optional[float] = None) -> bool:
        return True

    def close(self, timeout: Optional[float] = None) -> None:
        return None

    def stats(self) -> dict[str, Any]:
        return {
            "sent": self._sent,
            "failed": self._failed,
            "dropped": self._dropped,
            "queued": 0,
            "mode": "fetch",
        }


def runtime_event(
    runtime: Optional[ConstrainedRuntime] = None,
    *,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> dict[str, Any]:
    current = detect_constrained_runtime() if runtime is None else runtime
    event = {
        "type": "constrained_runtime",
        "detected": current is not None,
        "capabilities": current.as_dict() if current is not None else {},
    }
    if handler is not None:
        handler(event)
    return event


def _ok(response: Any) -> bool:
    if isinstance(response, Mapping):
        if "ok" in response:
            value = response.get("ok")
            if isinstance(value, bool):
                return value
        status = response.get("status")
        if type(status) is int:
            return 200 <= status < 300
        return False
    ok = getattr(response, "ok", None)
    if isinstance(ok, bool):
        return ok
    status = getattr(response, "status", None)
    if type(status) is int:
        return 200 <= status < 300
    return bool(response)


def _has(values: Mapping[str, str], *keys: str) -> bool:
    return any(str(values.get(key, "")).strip() for key in keys)


def _module_loaded(modules: list[str], name: str) -> bool:
    return any(item == name or item.startswith(name + ".") for item in modules)


__all__ = [
    "ConstrainedRuntime",
    "FetchTransport",
    "detect_constrained_runtime",
    "runtime_event",
]
