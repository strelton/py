import os
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class ReloaderState:
    kind: str
    role: str
    should_init: bool
    reason: str


def detect_reloader(
    env: Optional[Mapping[str, str]] = None,
    argv: Optional[Sequence[str]] = None,
    *,
    multiprocessing_child: Optional[bool] = None,
) -> ReloaderState:
    values = dict(os.environ if env is None else env)
    arguments = list(sys.argv if argv is None else argv)
    lowered = [str(argument).lower() for argument in arguments]

    if _truthy(values.get("RUN_MAIN")) or _truthy(
        values.get("DJANGO_AUTORELOAD_ENV")
    ):
        return ReloaderState(
            "django", "child", True, "django-autoreload-child"
        )
    if _has_command(lowered, "runserver") and not _has_flag(
        lowered, "--noreload"
    ):
        return ReloaderState(
            "django", "parent", False, "django-runserver-parent"
        )

    if _truthy(values.get("WERKZEUG_RUN_MAIN")) or values.get(
        "WERKZEUG_SERVER_FD"
    ):
        return ReloaderState(
            "flask", "child", True, "werkzeug-reloader-child"
        )
    if "WERKZEUG_RUN_MAIN" in values and _flask_run(lowered):
        return ReloaderState(
            "flask", "parent", False, "werkzeug-reloader-parent"
        )
    if _flask_debug(values) and _flask_run(lowered):
        return ReloaderState(
            "flask", "parent", False, "flask-debug-reloader-parent"
        )

    if _has_flag(lowered, "--reload") and _uvicorn(lowered):
        child = (
            multiprocessing_child
            if multiprocessing_child is not None
            else _multiprocessing_child()
        )
        if child:
            return ReloaderState(
                "uvicorn", "child", True, "uvicorn-reload-child"
            )
        return ReloaderState(
            "uvicorn", "parent", False, "uvicorn-reload-parent"
        )

    return ReloaderState("none", "none", True, "no reloader detected")


def _truthy(value: object) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def _has_command(argv: list[str], command: str) -> bool:
    return any(
        argument == command or argument.endswith(f"/{command}")
        for argument in argv
    )


def _has_flag(argv: list[str], flag: str) -> bool:
    return any(argument == flag or argument.startswith(f"{flag}=") for argument in argv)


def _flask_run(argv: list[str]) -> bool:
    return "flask" in argv and "run" in argv


def _flask_debug(values: Mapping[str, str]) -> bool:
    if _truthy(values.get("FLASK_DEBUG")):
        return True
    return str(values.get("FLASK_ENV", "")).strip().lower() == "development"


def _uvicorn(argv: list[str]) -> bool:
    return any(
        argument == "uvicorn"
        or argument.endswith("/uvicorn")
        or argument.endswith("uvicorn.exe")
        for argument in argv
    )


def _multiprocessing_child() -> bool:
    try:
        import multiprocessing

        return multiprocessing.parent_process() is not None
    except Exception:
        return False


__all__ = ["ReloaderState", "detect_reloader"]
