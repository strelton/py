import os
import shlex
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Optional


class LauncherError(ValueError):
    pass


@dataclass(frozen=True)
class LauncherFacts:
    name: str
    workers: int = 1
    threads: int = 1
    worker_class: str = ""
    preload: bool = False
    max_requests: Optional[int] = None
    timeout: Optional[float] = None
    async_mode: bool = False
    lazy_apps: bool = False
    command: str = ""

    def __post_init__(self) -> None:
        if self.workers < 1 or self.threads < 1:
            raise LauncherError("worker and thread counts must be positive")

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "workers": self.workers,
            "threads": self.threads,
            "worker_class": self.worker_class,
            "preload": self.preload,
            "max_requests": self.max_requests,
            "timeout": self.timeout,
            "async_mode": self.async_mode,
            "lazy_apps": self.lazy_apps,
        }


def detect_launcher(
    argv: Optional[Sequence[str]] = None,
    environ: Optional[Mapping[str, str]] = None,
) -> Optional[LauncherFacts]:
    args = list(argv if argv is not None else sys.argv)
    values = os.environ if environ is None else environ
    name = _name(args, values)
    if name is None:
        return None
    if name == "gunicorn":
        return _gunicorn(args)
    if name == "uvicorn":
        return _uvicorn(args)
    if name == "uwsgi":
        return _uwsgi(args)
    if name == "hypercorn":
        return _hypercorn(args)
    if name == "daphne":
        return _daphne(args)
    return None


def _name(args: Sequence[str], environ: Mapping[str, str]) -> Optional[str]:
    if environ.get("GUNICORN_CMD_ARGS"):
        return "gunicorn"
    if environ.get("UWSGI_ORIGINAL_CMD") or "uwsgi" in environ.get("SERVER_SOFTWARE", ""):
        return "uwsgi"
    for value in args[:4]:
        base = os.path.basename(str(value)).lower()
        for candidate in ("gunicorn", "uvicorn", "uwsgi", "hypercorn", "daphne"):
            if base == candidate or base.startswith(candidate):
                return candidate
    return None


def _gunicorn(args: Sequence[str]) -> LauncherFacts:
    workers = _int(_option(args, "-w", "--workers"), 1)
    threads = _int(_option(args, "--threads"), 1)
    worker_class = _option(args, "-k", "--worker-class") or "sync"
    return LauncherFacts(
        "gunicorn",
        workers=workers,
        threads=threads,
        worker_class=worker_class,
        preload=_flag(args, "--preload"),
        max_requests=_optional_int(_option(args, "--max-requests")),
        timeout=_optional_float(_option(args, "-t", "--timeout")),
        command=shlex.join(args),
    )


def _uvicorn(args: Sequence[str]) -> LauncherFacts:
    workers = _int(_option(args, "--workers"), 1)
    return LauncherFacts(
        "uvicorn",
        workers=workers,
        threads=1,
        worker_class="asgi",
        preload=_flag(args, "--reload"),
        timeout=_optional_float(_option(args, "--timeout-keep-alive")),
        async_mode=True,
        command=shlex.join(args),
    )


def _uwsgi(args: Sequence[str]) -> LauncherFacts:
    processes = _int(_option(args, "-p", "--processes"), 1)
    threads = _int(_option(args, "-t", "--threads"), 1)
    return LauncherFacts(
        "uwsgi",
        workers=processes,
        threads=threads,
        worker_class="threads" if threads > 1 else "sync",
        preload=not _flag(args, "--lazy-apps"),
        max_requests=_optional_int(_option(args, "--max-requests")),
        timeout=_optional_float(_option(args, "--harakiri")),
        lazy_apps=_flag(args, "--lazy-apps"),
        command=shlex.join(args),
    )


def _hypercorn(args: Sequence[str]) -> LauncherFacts:
    workers = _int(_option(args, "--workers"), 1)
    return LauncherFacts(
        "hypercorn",
        workers=workers,
        threads=1,
        worker_class="asgi",
        timeout=_optional_float(_option(args, "--graceful-timeout")),
        async_mode=True,
        command=shlex.join(args),
    )


def _daphne(args: Sequence[str]) -> LauncherFacts:
    return LauncherFacts(
        "daphne",
        workers=1,
        threads=1,
        worker_class="asgi",
        timeout=_optional_float(_option(args, "--websocket_timeout")),
        async_mode=True,
        command=shlex.join(args),
    )


def _option(args: Sequence[str], *names: str) -> Optional[str]:
    for index, value in enumerate(args):
        for name in names:
            if value == name and index + 1 < len(args):
                return str(args[index + 1])
            if value.startswith(name + "="):
                return value.split("=", 1)[1]
    return None


def _flag(args: Sequence[str], name: str) -> bool:
    return any(value == name or value.startswith(name + "=") for value in args)


def _int(value: Optional[str], default: int) -> int:
    try:
        return max(1, int(value)) if value is not None else default
    except (TypeError, ValueError):
        return default


def _optional_int(value: Optional[str]) -> Optional[int]:
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _optional_float(value: Optional[str]) -> Optional[float]:
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        return None


__all__ = ["LauncherError", "LauncherFacts", "detect_launcher"]
