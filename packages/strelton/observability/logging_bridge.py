from __future__ import annotations

import logging
import threading
from typing import Optional, cast

from strelton.core.breadcrumbs import add_breadcrumb, logging_enabled

_MARKER = "_strelton_breadcrumb_handler"
_LOCAL = threading.local()


class StreltonLoggingHandler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        if not logging_enabled():
            return
        if getattr(_LOCAL, "active", False):
            return
        if record.name == "strelton" or record.name.startswith("strelton."):
            return
        try:
            _LOCAL.active = True
            add_breadcrumb(
                "log",
                record.getMessage(),
                level=record.levelname.lower(),
                data={"logger": record.name},
            )
        except Exception:
            return
        finally:
            _LOCAL.active = False


def install_logging(
    logger: Optional[logging.Logger] = None,
    level: int = logging.INFO,
) -> StreltonLoggingHandler:
    target = logger or logging.getLogger()
    for handler in target.handlers:
        if getattr(handler, _MARKER, False):
            return cast(StreltonLoggingHandler, handler)
    handler = StreltonLoggingHandler(level)
    setattr(handler, _MARKER, True)
    target.addHandler(handler)
    return handler


def uninstall_logging(handler: Optional[StreltonLoggingHandler] = None) -> None:
    target = logging.getLogger()
    for existing in list(target.handlers):
        if not getattr(existing, _MARKER, False):
            continue
        if handler is not None and existing is not handler:
            continue
        target.removeHandler(existing)
        existing.close()


__all__ = ["StreltonLoggingHandler", "install_logging", "uninstall_logging"]
