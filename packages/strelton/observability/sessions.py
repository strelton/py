import contextlib
import contextvars
import functools
import inspect
import json
import os
import random
import re
import secrets
import tempfile
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from strelton.core.environment import detect
from strelton.core.safe_value import (
    safe_float,
    safe_int,
    safe_items,
    safe_mapping,
    safe_text,
    sanitize,
)

_SAFE_NAME = re.compile(r"[^A-Za-z0-9_.-]+")


@dataclass
class SessionSampler:
    sample_rate: float = 1.0
    seed: Optional[int] = None
    _random: random.Random = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.sample_rate = max(0.0, min(1.0, safe_float(self.sample_rate, 1.0)))
        try:
            self._random = random.Random(self.seed)
        except Exception:
            self._random = random.Random()

    def should_sample(self) -> bool:
        if self.sample_rate >= 1.0:
            return True
        if self.sample_rate <= 0.0:
            return False
        return self._random.random() < self.sample_rate


class Session:
    def __init__(
        self,
        name: str,
        *,
        mode: str = "request",
        sample_rate: float = 1.0,
        marker_dir: Optional[Path] = None,
        attributes: Optional[Mapping[str, Any]] = None,
    ) -> None:
        name_text = safe_text(name, limit=200)
        if not name_text.strip():
            name_text = "session"
        mode_text = safe_text(mode)
        if mode_text not in {"application", "request", "process"}:
            mode_text = "request"
        self.name = name_text
        self.mode = mode_text
        self.sampler = SessionSampler(sample_rate)
        self.marker_dir = marker_dir
        self.attributes = safe_mapping(attributes)
        self.session_id = secrets.token_hex(16)
        self.started = 0.0
        self._started_wall = 0.0
        self._marker_path: Optional[Path] = None
        self._sampled = True

    def start(self) -> "Session":
        self.started = time.perf_counter()
        self._started_wall = time.time()
        self._sampled = self.sampler.should_sample()
        if self.mode == "process":
            self._begin_process()
        return self

    def finish(self, status: str = "ok", errors: int = 0) -> None:
        self._finish(status, errors)
        if self.mode == "process":
            self._remove_marker()

    def __enter__(self) -> "Session":
        return self.start()

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        status = _status(exc_type, exc)
        errors = 1 if exc_type is not None else 0
        self.finish(status, errors)

    def __call__(self, function: Callable[..., Any]) -> Callable[..., Any]:
        if inspect.iscoroutinefunction(function):

            @functools.wraps(function)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                with self._fresh():
                    return await function(*args, **kwargs)

            return async_wrapper

        @functools.wraps(function)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            with self._fresh():
                return function(*args, **kwargs)

        return wrapper

    def _fresh(self) -> "Session":
        return Session(
            self.name,
            mode=self.mode,
            sample_rate=self.sampler.sample_rate,
            marker_dir=self.marker_dir,
            attributes=self.attributes,
        )

    def _begin_process(self) -> None:
        try:
            path = _marker_path(self.name, self.marker_dir)
            previous = _read_marker(path)
            if previous:
                _emit_marker(previous, "crashed")
            path.parent.mkdir(parents=True, exist_ok=True)
            with contextlib.suppress(OSError):
                os.chmod(path.parent, 0o700)
            marker = {
                "session_id": self.session_id,
                "name": self.name,
                "started": self._started_wall,
                "pid": os.getpid(),
                **_detected(),
            }
            temporary = path.with_name(path.name + ".tmp")
            temporary.write_text(json.dumps(marker, sort_keys=True), encoding="utf-8")
            with contextlib.suppress(OSError):
                os.chmod(temporary, 0o600)
            os.replace(temporary, path)
            self._marker_path = path
        except Exception:
            self._marker_path = None

    def _remove_marker(self) -> None:
        path = self._marker_path
        if path is None:
            return
        marker = _read_marker(path)
        if marker and marker.get("session_id") == self.session_id:
            with contextlib.suppress(OSError):
                path.unlink()
        self._marker_path = None

    def _finish(self, status: str, errors: int) -> None:
        if not self._sampled:
            return
        _emit(
            self.session_id,
            self.name,
            self.mode,
            status,
            max(0.0, time.perf_counter() - self.started),
            errors,
            self.attributes,
        )


_current_session: contextvars.ContextVar[Optional[Session]] = contextvars.ContextVar(
    "strelton_session",
    default=None,
)


def start_session(session_mode: str = "application") -> Session:
    mode_text = safe_text(session_mode)
    if mode_text not in {"application", "request", "process"}:
        mode_text = "application"
    session = Session(mode_text, mode=mode_text)
    session.start()
    _current_session.set(session)
    return session


def end_session(status: str = "ok") -> None:
    session = _current_session.get()
    if session is None:
        return
    _current_session.set(None)
    session.finish(status)


def request_session(
    name: str,
    *,
    sample_rate: float = 1.0,
    attributes: Optional[Mapping[str, Any]] = None,
) -> Session:
    return Session(
        name,
        mode="request",
        sample_rate=sample_rate,
        attributes=attributes,
    )


def process_session(
    name: str,
    *,
    sample_rate: float = 1.0,
    marker_dir: Optional[Path] = None,
    attributes: Optional[Mapping[str, Any]] = None,
) -> Session:
    return Session(
        name,
        mode="process",
        sample_rate=sample_rate,
        marker_dir=marker_dir,
        attributes=attributes,
    )


def capture_session(
    name: str,
    status: str,
    *,
    mode: str = "request",
    duration: float = 0.0,
    errors: int = 0,
    attributes: Optional[Mapping[str, Any]] = None,
) -> Optional[str]:
    from strelton._facade import capture_event

    event = {
        "type": "session",
        "event_type": "session",
        "session_id": secrets.token_hex(16),
        "name": safe_text(name, limit=200),
        "mode": safe_text(mode),
        "status": safe_text(status),
        "duration": max(0.0, safe_float(duration)),
        "errors": max(0, safe_int(errors)),
    }
    cleaned = {
        safe_text(key, limit=100): sanitize(value)
        for key, value in safe_items(attributes)
    }
    if cleaned:
        event["attributes"] = dict(list(cleaned.items())[:50])
    return capture_event(event)


def _emit(
    session_id: str,
    name: str,
    mode: str,
    status: str,
    duration: float,
    errors: int,
    attributes: Mapping[str, Any],
) -> Optional[str]:
    from strelton._facade import capture_event

    event = {
        "type": "session",
        "event_type": "session",
        "session_id": session_id,
        "name": name,
        "mode": mode,
        "status": status,
        "duration": duration,
        "errors": errors,
        **_detected(),
    }
    cleaned = {
        safe_text(key, limit=100): sanitize(value)
        for key, value in safe_items(attributes)
    }
    if cleaned:
        event["attributes"] = dict(list(cleaned.items())[:50])
    return capture_event(event)


def _emit_marker(marker: Mapping[str, Any], status: str) -> None:
    values = safe_mapping(marker)
    started = values.get("started")
    duration = 0.0
    if isinstance(started, (int, float)):
        duration = max(0.0, time.time() - safe_float(started))
    _emit(
        safe_text(values.get("session_id", secrets.token_hex(16))),
        safe_text(values.get("name", "process"), limit=200),
        "process",
        status,
        duration,
        1 if safe_text(status) == "crashed" else 0,
        {},
    )


def _status(exc_type: Any, exc: Any) -> str:
    if exc_type is None:
        return "ok"
    if isinstance(exc, Exception):
        return "errored"
    return "crashed"


def _detected() -> dict[str, str]:
    detection = detect()
    return {
        "release": detection.release,
        "environment": detection.environment,
    }


def _marker_path(name: str, marker_dir: Optional[Path]) -> Path:
    root = marker_dir
    if root is None:
        base = os.environ.get("STRELTON_QUEUE_DIR", tempfile.gettempdir())
        root = Path(base) / "strelton-sessions"
    safe = _SAFE_NAME.sub("-", name).strip("-") or "session"
    return root / f"{safe[:120]}.json"


def _read_marker(path: Path) -> Optional[dict[str, Any]]:
    try:
        if not path.is_file() or path.stat().st_size > 8192:
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


__all__ = [
    "Session",
    "SessionSampler",
    "capture_session",
    "end_session",
    "process_session",
    "request_session",
    "start_session",
]
