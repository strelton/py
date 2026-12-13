import asyncio
import gc
import json
import sys
import threading

from strelton.hooks import capture_message, install_hooks

calls = []
original_calls = []


def handler(snapshot):
    calls.append(snapshot)


def original_excepthook(exc_type, exc_value, exc_traceback):
    original_calls.append("excepthook")


def original_threading(args):
    original_calls.append("threading")


def original_unraisable(args):
    original_calls.append("unraisable")


class Boom:
    def __del__(self):
        raise ValueError("unraisable")


def main() -> int:
    saved_excepthook = sys.excepthook
    saved_threading = threading.excepthook
    saved_unraisable = sys.unraisablehook
    sys.excepthook = original_excepthook
    threading.excepthook = original_threading
    sys.unraisablehook = original_unraisable
    loop = asyncio.new_event_loop()
    loop_messages = []

    def original_loop(loop_, context):
        loop_messages.append(context.get("message"))

    loop.set_exception_handler(original_loop)
    hooks = install_hooks(handler, asyncio_loop=loop)
    try:
        sys.excepthook(ValueError, ValueError("boom"), None)
        threading.excepthook(
            threading.ExceptHookArgs(
                (ValueError, ValueError("thread"), None, threading.current_thread())
            )
        )
        Boom()
        gc.collect()
        loop.call_exception_handler(
            {"message": "async boom", "exception": ValueError("async")}
        )
        hooks.uninstall()
        before = len(calls)

        def broken(snapshot):
            raise RuntimeError("handler")

        broken_hooks = install_hooks(broken)
        sys.excepthook(ValueError, ValueError("boom2"), None)
        broken_hooks.uninstall()
        isolated = len(calls) == before
        restored = sys.excepthook is original_excepthook
    finally:
        sys.excepthook = saved_excepthook
        threading.excepthook = saved_threading
        sys.unraisablehook = saved_unraisable
        loop.close()
    mechanisms = {call.get("mechanism") for call in calls}
    message = capture_message("hello 0xdeadbeef", "warning")
    checks = {
        "excepthook": "excepthook" in mechanisms,
        "threading": "threading" in mechanisms,
        "unraisable": "unraisable" in mechanisms,
        "asyncio": "asyncio" in mechanisms,
        "original_excepthook": "excepthook" in original_calls,
        "original_threading": "threading" in original_calls,
        "original_unraisable": "unraisable" in original_calls,
        "original_loop": "async boom" in loop_messages,
        "isolated": isolated,
        "restored": restored,
        "message": message.get("severity") == "warning",
        "message_normalised": "0xdeadbeef" not in str(message.get("message", "")),
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
