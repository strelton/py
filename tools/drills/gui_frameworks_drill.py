import json
import sys

from strelton.integrations.gui import (
    GuiExceptionHooks,
    detect_gui_framework,
    install_gui_hooks,
)


class FakeTk:
    def __init__(self) -> None:
        self.reported = False

    def report_callback_exception(self, exc_type, exc_value, exc_traceback) -> None:
        self.reported = True


class FakeQt:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.called = False

    def notify(self, receiver, event) -> bool:
        self.called = True
        if self.fail:
            raise RuntimeError("secret widget text")
        return True


def main() -> int:
    events: list[dict] = []
    detected_qt = detect_gui_framework(["PyQt6.QtWidgets", "json"])
    detected_tk = detect_gui_framework(["tkinter"])
    detected_none = detect_gui_framework(["json"])

    tk = FakeTk()
    tk_hooks = install_gui_hooks(events.append, framework="tkinter", app=tk)
    tk.report_callback_exception(ValueError, ValueError("secret widget text"), None)
    tk_hooks.uninstall()
    tk_event = events[-1]
    tk_restored = "report_callback_exception" not in vars(tk)

    qt = FakeQt(fail=True)
    qt_hooks = GuiExceptionHooks(events.append, framework="qt", app=qt)
    qt_hooks.install()
    qt_result = qt.notify(object(), object())
    qt_hooks.uninstall()
    qt_event = events[-1]

    stack_events: list[dict] = []
    stack_hooks = GuiExceptionHooks(
        stack_events.append,
        framework="kivy",
        privacy="stack",
    )
    original = sys.excepthook
    sys.excepthook = lambda *args: None
    stack_hooks.install()
    try:
        sys.excepthook(ValueError, ValueError("secret widget text"), None)
    finally:
        stack_hooks.uninstall()
        sys.excepthook = original
    stack_event = stack_events[-1]

    invalid = 0
    for call in (
        lambda: GuiExceptionHooks(events.append, framework="", privacy="metadata_only"),
        lambda: GuiExceptionHooks(events.append, framework="qt", privacy="all"),
        lambda: install_gui_hooks(events.append, modules=["json"]),
    ):
        try:
            call()
        except ValueError:
            invalid += 1

    checks = {
        "detect": detected_qt is not None
        and detected_qt.name == "qt"
        and detected_qt.module == "PyQt6.QtWidgets"
        and detected_tk is not None
        and detected_tk.name == "tkinter"
        and detected_none is None,
        "tkinter": tk.reported
        and tk_event["type"] == "gui_exception"
        and tk_event["framework"] == "tkinter"
        and tk_event["mechanism"] == "callback"
        and tk_event["exception_type"] == "ValueError"
        and tk_restored,
        "qt": qt.called
        and qt_result is False
        and qt_event["mechanism"] == "notify"
        and qt_event["framework"] == "qt",
        "stack": stack_event["privacy"] == "stack"
        and "frames" in stack_event
        and stack_event["message_captured"] is False,
        "privacy": "secret" not in json.dumps(events).lower()
        and "secret" not in json.dumps(stack_events).lower()
        and all(event.get("message_captured") is False for event in events),
        "invalid": invalid == 3,
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
