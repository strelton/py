from __future__ import annotations

import contextlib
import sys
import threading
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Optional

if TYPE_CHECKING:
    import asyncio

from .safe_value import safe_text
from .stack import capture_exception, normalize_message

_Handler = Callable[[dict[str, Any]], None]


class Hooks:
    def __init__(self, handler: _Handler) -> None:
        self._handler = handler
        self._lock = threading.Lock()
        self._installed = False
        self._original_excepthook: Optional[Callable[..., Any]] = None
        self._original_threading_hook: Optional[Callable[[Any], Any]] = None
        self._original_unraisable_hook: Optional[Callable[[Any], Any]] = None
        self._loop: Optional[Any] = None
        self._original_loop_handler: Optional[Callable[[Any, dict[str, Any]], Any]] = None
        self._excepthook_bound = self._excepthook
        self._threading_hook_bound = self._threading_hook
        self._unraisable_hook_bound = self._unraisable_hook
        self._asyncio_handler_bound = self._asyncio_handler

    def install(
        self,
        asyncio_loop: Optional[Any] = None,
    ) -> None:
        with self._lock:
            if self._installed:
                return
            self._original_excepthook = sys.excepthook
            sys.excepthook = self._excepthook_bound
            self._original_threading_hook = threading.excepthook
            threading.excepthook = self._threading_hook_bound
            self._original_unraisable_hook = sys.unraisablehook
            sys.unraisablehook = self._unraisable_hook_bound
            loop = asyncio_loop
            asyncio_module = sys.modules.get("asyncio")
            if loop is None and asyncio_module is not None:
                try:
                    loop = asyncio_module.get_running_loop()
                except RuntimeError:
                    loop = None
            if loop is not None:
                self._loop = loop
                self._original_loop_handler = loop.get_exception_handler()
                loop.set_exception_handler(self._asyncio_handler_bound)
            self._installed = True

    def uninstall(self) -> None:
        with self._lock:
            if not self._installed:
                return
            if sys.excepthook is self._excepthook_bound and self._original_excepthook is not None:
                sys.excepthook = self._original_excepthook
            if (
                threading.excepthook is self._threading_hook_bound
                and self._original_threading_hook is not None
            ):
                threading.excepthook = self._original_threading_hook
            if (
                sys.unraisablehook is self._unraisable_hook_bound
                and self._original_unraisable_hook is not None
            ):
                sys.unraisablehook = self._original_unraisable_hook
            loop = self._loop
            if (
                loop is not None
                and not loop.is_closed()
                and loop.get_exception_handler() is self._asyncio_handler_bound
            ):
                loop.set_exception_handler(self._original_loop_handler)
            self._installed = False

    def _emit(self, exc: BaseException, mechanism: str, **extra: Any) -> None:
        if getattr(exc, "__strelton_captured__", False):
            return
        try:
            snapshot = capture_exception(exc)
            snapshot["mechanism"] = {"type": mechanism, "handled": False}
            snapshot.update(extra)
            self._handler(snapshot)
        except Exception:
            return

    def _excepthook(
        self,
        exc_type: type[BaseException],
        exc_value: BaseException,
        exc_traceback: Any,
    ) -> None:
        self._emit(exc_value, "excepthook")
        original = self._original_excepthook
        if original is not None:
            original(exc_type, exc_value, exc_traceback)

    def _threading_hook(self, args: Any) -> None:
        try:
            exc = args.exc_value
        except Exception:
            exc = None
        try:
            thread = args.thread
        except Exception:
            thread = None
        name = ""
        if thread is not None:
            try:
                candidate = thread.name
            except Exception:
                candidate = ""
            if isinstance(candidate, str):
                name = candidate
        if isinstance(exc, BaseException):
            self._emit(exc, "threading", thread=name)
        original = self._original_threading_hook
        if original is not None:
            original(args)

    def _unraisable_hook(self, args: Any) -> None:
        try:
            exc = args.exc_value
        except Exception:
            exc = None
        try:
            err_msg = args.err_msg
        except Exception:
            err_msg = ""
        if isinstance(exc, BaseException):
            self._emit(
                exc,
                "unraisable",
                err_msg=err_msg if isinstance(err_msg, str) else "",
            )
        original = self._original_unraisable_hook
        if original is not None:
            original(args)

    def _asyncio_handler(
        self,
        loop: asyncio.AbstractEventLoop,
        context: dict[str, Any],
    ) -> None:
        import asyncio

        exc = context.get("exception")
        message = context.get("message", "")
        if isinstance(exc, BaseException):
            details = _task_details(context.get("task") or context.get("future"), exc)
            details["message"] = message if isinstance(message, str) else ""
            if isinstance(exc, asyncio.CancelledError):
                details["cancelled"] = True
            self._emit(exc, "asyncio", **details)
        elif isinstance(message, str):
            with contextlib.suppress(Exception):
                self._handler(
                    {
                        "type": "asyncio",
                        "mechanism": "asyncio",
                        "message": message,
                    }
                )
        original = self._original_loop_handler
        if original is not None:
            original(loop, context)
        else:
            loop.default_exception_handler(context)


def _task_details(task: Any, exc: Any = None) -> dict[str, Any]:
    if task is None:
        return {}
    details: dict[str, Any] = {}
    try:
        name = task.get_name()
    except Exception:
        name = ""
    if isinstance(name, str) and name:
        details["task"] = name[:256]
    with contextlib.suppress(Exception):
        details["cancelled"] = bool(task.cancelled())
    try:
        chain = _await_chain(task.get_coro(), exc)
    except Exception:
        chain = []
    if chain:
        details["await_chain"] = chain
    return details


def _await_chain(coro: Any, exc: Any = None, limit: int = 20) -> list[dict[str, Any]]:
    chain: list[dict[str, Any]] = []
    seen: set[int] = set()
    current = coro
    while current is not None and len(chain) < limit:
        if id(current) in seen:
            break
        seen.add(id(current))
        code = getattr(current, "cr_code", None) or getattr(current, "gi_code", None)
        if code is not None:
            chain.append(
                {
                    "function": str(getattr(code, "co_name", ""))[:256],
                    "file": str(getattr(code, "co_filename", ""))[:1024],
                    "line": int(getattr(code, "co_firstlineno", 0)),
                }
            )
        current = getattr(current, "cr_await", None) or getattr(current, "gi_yieldfrom", None)
    if len(chain) < 2 and exc is not None:
        seen.clear()
        tb = getattr(exc, "__traceback__", None)
        while tb is not None and len(chain) < limit:
            frame = tb.tb_frame
            code = frame.f_code
            key = id(code)
            if key not in seen:
                seen.add(key)
                chain.append(
                    {
                        "function": str(code.co_name)[:256],
                        "file": str(code.co_filename)[:1024],
                        "line": int(tb.tb_lineno),
                    }
                )
            tb = tb.tb_next
    return chain


def install_hooks(
    handler: _Handler,
    asyncio_loop: Optional[asyncio.AbstractEventLoop] = None,
) -> Hooks:
    hooks = Hooks(handler)
    hooks.install(asyncio_loop)
    return hooks


def capture_message(message: str, severity: str = "error") -> dict[str, Any]:
    return {
        "type": "message",
        "mechanism": "manual",
        "message": normalize_message(message),
        "severity": safe_text(severity, default="error"),
    }


__all__ = ["Hooks", "capture_message", "install_hooks"]
