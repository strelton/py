from __future__ import annotations

import os
import re
import stat
import sys
import threading
from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any, Optional

_SECRET_NAME = re.compile(
    r"(?:^|_)(?:api[_-]?key|secret|token|password|passwd|credential|private[_-]?key)(?:$|_)",
    re.IGNORECASE,
)
_UNSAFE_MODULES = ("pickle", "cPickle", "yaml", "subprocess", "ctypes")
_AUDIT_EVENTS = {
    "exec": "exec",
    "eval": "eval",
    "os.system": "shell",
    "subprocess.Popen": "shell",
    "socket.getaddrinfo": "outbound",
}


class SecuritySignals:
    def __init__(
        self,
        *,
        environment: Optional[Mapping[str, str]] = None,
        unsafe_modules: Optional[tuple[str, ...]] = None,
        env_paths: Optional[Iterable[str | Path]] = None,
    ) -> None:
        self._environment = environment if environment is not None else os.environ
        self._unsafe_modules = unsafe_modules or _UNSAFE_MODULES
        self._env_paths = tuple(Path(path) for path in (env_paths or ()))
        self._counts: Counter[str] = Counter()
        self._outbound: Counter[str] = Counter()
        self._lock = threading.Lock()
        self._installed = False

    def install(self) -> None:
        if self._installed:
            return
        self._installed = True
        sys.addaudithook(self._audit)

    def _audit(self, event: str, args: tuple[Any, ...]) -> None:
        kind = _AUDIT_EVENTS.get(event)
        if kind is None:
            return
        if kind == "outbound":
            host = str(args[0]) if args else "unknown"
            self.record_outbound(host)
            return
        with self._lock:
            self._counts[kind] += 1

    def record_outbound(self, host: str) -> None:
        normalized = str(host).strip().lower().split(":", 1)[0]
        if not normalized:
            return
        with self._lock:
            self._outbound[normalized] += 1

    def secret_env_names(self) -> list[str]:
        return sorted(
            name
            for name in self._environment
            if _SECRET_NAME.search(name)
        )

    def unsafe_modules(self) -> list[str]:
        return sorted(name for name in self._unsafe_modules if name in sys.modules)

    def env_file_signals(self) -> list[dict[str, Any]]:
        signals: list[dict[str, Any]] = []
        for path in self._env_paths:
            try:
                info = path.stat()
            except OSError:
                continue
            signals.append(
                {
                    "name": path.name,
                    "mode": stat.S_IMODE(info.st_mode),
                    "permissive": bool(info.st_mode & (stat.S_IRGRP | stat.S_IROTH)),
                }
            )
        return signals

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            counts = dict(self._counts)
            outbound = dict(self._outbound)
        return {
            "eval_count": counts.get("eval", 0),
            "exec_count": counts.get("exec", 0),
            "shell_count": counts.get("shell", 0),
            "outbound": outbound,
            "secret_env_names": self.secret_env_names(),
            "env_files": self.env_file_signals(),
            "unsafe_modules": self.unsafe_modules(),
        }


__all__ = ["SecuritySignals"]
