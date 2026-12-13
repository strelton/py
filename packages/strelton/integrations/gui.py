import sys
import threading
from dataclasses import dataclass
from typing import Any, Callable, Optional

from strelton.core.stack import capture_exception

_GUI_MODULES = (
    ("qt", ("PySide6", "PySide2", "PyQt6", "PyQt5")),
    ("tkinter", ("tkinter",)),
    ("kivy", ("kivy",)),
    ("wx", ("wx",)),
)
_HANDLER = Callable[[dict[str, Any]], Any]


@dataclass(frozen=True)
class GuiFramework:
    name: str
    module: str

    def as_dict(self) -> dict[str, Any]:
        return {"name": self.name, "module": self.module}


def detect_gui_framework(
    modules: Optional[list[str]] = None,
) -> Optional[GuiFramework]:
    loaded = modules if modules is not None else list(sys.modules)
    for name, prefixes in _GUI_MODULES:
        for module in loaded:
            if any(module == prefix or module.startswith(prefix + ".") for prefix in prefixes):
                return GuiFramework(name, module)
    return None


class GuiExceptionHooks:
    def __init__(
        self,
        handler: _HANDLER,
        *,
        framework: str,
        app: Any = None,
        privacy: str = "metadata_only",
    ) -> None:
        if privacy not in {"metadata_only", "stack"}:
            raise ValueError("privacy must be metadata_only or stack")
        self.handler = handler
        self.framework = _framework_name(framework)
        self.app = app
        self.privacy = privacy
        self._lock = threading.Lock()
        self._installed = False
        self._original_excepthook: Optional[Callable[..., Any]] = None
        self._excepthook_bound = self._excepthook
        self._original_report: Optional[Callable[..., Any]] = None
        self._report_bound = self._report_callback_exception
        self._report_instance = False
        self._original_notify: Optional[Callable[..., Any]] = None
        self._notify_bound = self._notify
        self._notify_instance = False

    def install(self) -> None:
        with self._lock:
            if self._installed:
                return
            self._original_excepthook = sys.excepthook
            sys.excepthook = self._excepthook_bound
            if self.app is not None:
                report = getattr(self.app, "report_callback_exception", None)
                if callable(report):
                    self._original_report = report
                    self._report_instance = _is_instance_attr(
                        self.app, "report_callback_exception"
                    )
                    self.app.report_callback_exception = self._report_bound
                notify = getattr(self.app, "notify", None)
                if callable(notify):
                    self._original_notify = notify
                    self._notify_instance = _is_instance_attr(self.app, "notify")
                    self.app.notify = self._notify_bound
            self._installed = True

    def uninstall(self) -> None:
        with self._lock:
            if not self._installed:
                return
            if (
                sys.excepthook is self._excepthook_bound
                and self._original_excepthook is not None
            ):
                sys.excepthook = self._original_excepthook
            if self.app is not None:
                if self._original_report is not None:
                    if self._report_instance:
                        self.app.report_callback_exception = self._original_report
                    else:
                        _drop_instance_attr(self.app, "report_callback_exception")
                if self._original_notify is not None:
                    if self._notify_instance:
                        self.app.notify = self._original_notify
                    else:
                        _drop_instance_attr(self.app, "notify")
            self._installed = False

    def event(self, exc: BaseException, mechanism: str) -> dict[str, Any]:
        snapshot = capture_exception(exc)
        event: dict[str, Any] = {
            "type": "gui_exception",
            "framework": self.framework,
            "mechanism": mechanism,
            "exception_type": snapshot.get("type", type(exc).__name__),
            "privacy": self.privacy,
            "message_captured": False,
        }
        if self.privacy == "stack":
            event["frames"] = snapshot.get("frames", [])
            event["frames_truncated"] = snapshot.get("frames_truncated", False)
        return event

    def _emit(self, exc: BaseException, mechanism: str) -> None:
        try:
            self.handler(self.event(exc, mechanism))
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

    def _report_callback_exception(
        self,
        exc_type: type[BaseException],
        exc_value: BaseException,
        exc_traceback: Any,
    ) -> None:
        self._emit(exc_value, "callback")
        original = self._original_report
        if original is not None:
            original(exc_type, exc_value, exc_traceback)

    def _notify(self, receiver: Any, event: Any) -> bool:
        try:
            result = (
                self._original_notify(receiver, event)
                if self._original_notify is not None
                else True
            )
        except BaseException as exc:
            self._emit(exc, "notify")
            return False
        return bool(result)


def install_gui_hooks(
    handler: _HANDLER,
    *,
    framework: Optional[str] = None,
    app: Any = None,
    modules: Optional[list[str]] = None,
    privacy: str = "metadata_only",
) -> GuiExceptionHooks:
    if framework is None:
        detected = detect_gui_framework(modules)
        if detected is None:
            raise ValueError("no GUI framework detected")
        name = detected.name
    else:
        name = framework
    hooks = GuiExceptionHooks(handler, framework=name, app=app, privacy=privacy)
    hooks.install()
    return hooks


def _framework_name(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("framework is required")
    return value.strip().lower()[:32]


def _is_instance_attr(target: Any, name: str) -> bool:
    try:
        return name in vars(target)
    except TypeError:
        return False


def _drop_instance_attr(target: Any, name: str) -> None:
    try:
        delattr(target, name)
    except (AttributeError, TypeError):
        return


__all__ = [
    "GuiExceptionHooks",
    "GuiFramework",
    "detect_gui_framework",
    "install_gui_hooks",
]
