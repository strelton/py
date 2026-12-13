import contextlib
import os
import sys
import threading
import uuid
from dataclasses import dataclass
from typing import Callable

_LOCK = threading.Lock()
_SEQUENCE = 0
_CALLBACKS: list[Callable[["ProcessIdentity"], None]] = []
_REGISTERED = False
_BOOT_ID = uuid.uuid4().hex


@dataclass(frozen=True)
class ProcessIdentity:
    pid: int
    ppid: int
    process_id: str
    boot_id: str
    model: str


def detect_process_model() -> str:
    env = os.environ
    if (
        env.get("AWS_LAMBDA_FUNCTION_NAME")
        or env.get("FUNCTIONS_WORKER_RUNTIME")
        or env.get("K_SERVICE")
        or env.get("VERCEL")
    ):
        return "serverless"
    if (
        env.get("GUNICORN_CMD_ARGS")
        or env.get("UWSGI_ORIGINAL_PROC_NAME")
        or "uwsgi" in sys.modules
    ):
        return "prefork"
    if env.get("KUBERNETES_SERVICE_HOST") or env.get("DYNO"):
        return "container"
    return "single"


def _new_identity() -> ProcessIdentity:
    return ProcessIdentity(
        pid=os.getpid(),
        ppid=os.getppid(),
        process_id=uuid.uuid4().hex,
        boot_id=_BOOT_ID,
        model=detect_process_model(),
    )


_IDENTITY = _new_identity()


def process_identity() -> ProcessIdentity:
    global _IDENTITY
    with _LOCK:
        if _IDENTITY.pid != os.getpid():
            _IDENTITY = _new_identity()
        return _IDENTITY


def refresh_identity() -> ProcessIdentity:
    global _IDENTITY
    with _LOCK:
        _IDENTITY = _new_identity()
        return _IDENTITY


def next_sequence() -> int:
    global _SEQUENCE
    with _LOCK:
        _SEQUENCE += 1
        return _SEQUENCE


def install_fork_handler(callback: Callable[[ProcessIdentity], None]) -> None:
    global _REGISTERED
    with _LOCK:
        _CALLBACKS.append(callback)
        if _REGISTERED:
            return
        if hasattr(os, "register_at_fork"):
            os.register_at_fork(after_in_child=_after_fork)
        _REGISTERED = True


def _after_fork() -> None:
    global _LOCK, _IDENTITY, _SEQUENCE
    _LOCK = threading.Lock()
    _IDENTITY = _new_identity()
    _SEQUENCE = 0
    for callback in list(_CALLBACKS):
        with contextlib.suppress(Exception):
            callback(_IDENTITY)


__all__ = [
    "ProcessIdentity",
    "detect_process_model",
    "install_fork_handler",
    "next_sequence",
    "process_identity",
    "refresh_identity",
]
