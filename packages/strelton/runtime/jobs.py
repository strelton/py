import functools
import inspect
import time
import uuid
from enum import Enum
from typing import Any, Callable, Literal, Optional

from strelton.core.safe_value import safe_float, safe_text, sanitize
from strelton.core.stack import capture_exception, normalize_message

_MAX_NAME = 200
_MAX_SCHEDULE = 120
_MAX_ERROR_MESSAGE = 512


class CheckInError(ValueError):
    pass


class CheckInStatus(str, Enum):
    IN_PROGRESS = "in_progress"
    OK = "ok"
    ERROR = "error"


_STATUSES = {status.value for status in CheckInStatus}


def capture_check_in(
    check_in_id: Optional[str] = None,
    status: str = "in_progress",
    *,
    monitor_slug: Optional[str] = None,
    monitor_config: Optional[dict[str, Any]] = None,
    duration: Optional[float] = None,
    schedule: Optional[str] = None,
    environment: Optional[str] = None,
    error: Optional[BaseException] = None,
    data: Optional[dict[str, Any]] = None,
) -> Optional[str]:
    from strelton._facade import capture_event

    identifier = _clean(check_in_id, _MAX_NAME) or uuid.uuid4().hex
    slug = _clean(monitor_slug, _MAX_NAME) or identifier
    status_value = _status(status)
    event: dict[str, Any] = {
        "type": "check_in",
        "event_type": "job",
        "monitor_slug": slug,
        "check_in_id": identifier,
        "status": status_value,
    }
    if monitor_config is not None:
        cleaned_config = sanitize(monitor_config)
        if isinstance(cleaned_config, dict):
            event["monitor_config"] = cleaned_config
    if duration is not None:
        event["duration"] = max(0.0, safe_float(duration))
    schedule_text = _clean(schedule, _MAX_SCHEDULE)
    if schedule_text:
        event["schedule"] = schedule_text
    environment_text = _clean(environment, _MAX_NAME)
    if environment_text:
        event["check_in_environment"] = environment_text
    if data is not None:
        cleaned = sanitize(data)
        if isinstance(cleaned, dict):
            event["data"] = cleaned
    if error is not None:
        try:
            snapshot = capture_exception(error, max_frames=1)
        except Exception:
            snapshot = {}
        event["error"] = {
            "type": snapshot.get("type", ""),
            "message": normalize_message(
                safe_text(snapshot.get("message", "")), _MAX_ERROR_MESSAGE
            ),
        }
    return capture_event(event)


class Monitor:
    def __init__(
        self,
        name: str,
        schedule: Optional[str] = None,
        environment: Optional[str] = None,
    ) -> None:
        self.name = _clean(name, _MAX_NAME) or "monitor"
        self.schedule = safe_text(schedule) or None
        self.environment = safe_text(environment) or None
        self._started = 0.0

    def __enter__(self) -> "Monitor":
        self._started = time.monotonic()
        _safe_capture(
            self.name,
            CheckInStatus.IN_PROGRESS.value,
            schedule=self.schedule,
            environment=self.environment,
        )
        return self

    def __exit__(
        self,
        exc_type: Optional[type[BaseException]],
        exc: Optional[BaseException],
        traceback: Any,
    ) -> Literal[False]:
        duration = max(0.0, time.monotonic() - self._started)
        status = CheckInStatus.OK.value
        if exc is not None:
            if isinstance(exc, SystemExit):
                try:
                    clean_exit = exc.code is None or exc.code == 0
                except Exception:
                    clean_exit = False
                status = (
                    CheckInStatus.OK.value
                    if clean_exit
                    else CheckInStatus.ERROR.value
                )
            else:
                status = CheckInStatus.ERROR.value
        _safe_capture(
            self.name,
            status,
            duration=duration,
            schedule=self.schedule,
            environment=self.environment,
            error=exc if status == CheckInStatus.ERROR.value else None,
        )
        return False

    def __call__(self, function: Callable[..., Any]) -> Callable[..., Any]:
        if inspect.iscoroutinefunction(function):

            @functools.wraps(function)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                with Monitor(self.name, self.schedule, self.environment):
                    return await function(*args, **kwargs)

            return async_wrapper

        @functools.wraps(function)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            with Monitor(self.name, self.schedule, self.environment):
                return function(*args, **kwargs)

        return wrapper


def monitor(
    name: str,
    schedule: Optional[str] = None,
    environment: Optional[str] = None,
) -> Monitor:
    return Monitor(name, schedule, environment)


def _status(value: str) -> str:
    text = safe_text(value)
    return text if text in _STATUSES else CheckInStatus.IN_PROGRESS.value


def _clean(value: Optional[str], limit: int) -> str:
    return safe_text(value, limit=limit).strip()


def _safe_capture(
    name: str,
    status: str,
    *,
    duration: Optional[float] = None,
    schedule: Optional[str] = None,
    environment: Optional[str] = None,
    error: Optional[BaseException] = None,
) -> None:
    try:
        capture_check_in(
            name,
            status,
            duration=duration,
            schedule=schedule,
            environment=environment,
            error=error,
        )
    except Exception:
        return


__all__ = [
    "CheckInError",
    "CheckInStatus",
    "Monitor",
    "capture_check_in",
    "capture_checkin",
    "monitor",
]


capture_checkin = capture_check_in
