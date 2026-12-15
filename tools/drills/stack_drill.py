import json
import os
from types import SimpleNamespace

from strelton.core import stack as stack_module
from strelton.runtime.timers import parse_cron
from strelton.stack import capture_exception


def inner(value: int) -> None:
    raise ValueError(f"boom 0xdeadbeef id={value}")


def middle() -> None:
    inner(1234567890123456)


def outer() -> None:
    middle()


def nested(depth: int) -> None:
    if depth <= 0:
        raise ValueError("bottom")
    try:
        nested(depth - 1)
    except ValueError as exc:
        raise RuntimeError(f"level {depth}") from exc


def cause_chain() -> dict:
    try:
        try:
            raise KeyError("inner")
        except KeyError as exc:
            raise RuntimeError("outer") from exc
    except RuntimeError as exc:
        return capture_exception(exc)


def suppressed_chain() -> dict:
    try:
        try:
            raise KeyError("inner")
        except KeyError:
            raise RuntimeError("outer") from None
    except RuntimeError as exc:
        return capture_exception(exc)


def main() -> int:
    try:
        outer()
    except ValueError as exc:
        snapshot = capture_exception(exc)
    try:
        outer()
    except ValueError as exc:
        limited = capture_exception(exc, max_frames=1)
    try:
        nested(3)
    except RuntimeError as exc:
        limited_chain = capture_exception(exc, max_chain=1)
    cause_snapshot = cause_chain()
    suppressed_snapshot = suppressed_chain()
    try:
        json.loads("{")
    except json.JSONDecodeError as exc:
        external_snapshot = capture_exception(exc)
    try:
        parse_cron("bad")
    except ValueError as exc:
        sdk_snapshot = capture_exception(exc)
    frames = snapshot.get("frames", [])
    external_frames = external_snapshot.get("frames", [])
    sdk_frames = sdk_snapshot.get("frames", [])
    functions = {frame.get("function") for frame in frames}
    original_abspath = stack_module.os.path.abspath
    try:
        stack_module.os.path.abspath = lambda path: (_ for _ in ()).throw(
            OSError("unresolvable")
        )
        fake_frame = SimpleNamespace(
            f_code=SimpleNamespace(co_filename="broken.py", co_name="broken"),
            f_globals={},
            f_locals={},
        )
        guarded = stack_module._frame_info(fake_frame, None, ())
    finally:
        stack_module.os.path.abspath = original_abspath
    checks = {
        "type": str(snapshot.get("type", "")).endswith("ValueError"),
        "message_address": "0xdeadbeef" not in str(snapshot.get("message", "")),
        "message_id": "1234567890123456" not in str(snapshot.get("message", "")),
        "frames": len(frames) >= 3,
        "functions": {"outer", "middle", "inner"}.issubset(functions),
        "in_app": all(
            bool(frame.get("in_app"))
            for frame in frames
            if frame.get("function") in {"outer", "middle", "inner"}
        ),
        "relative": all(
            not str(frame.get("filename", "")).startswith("/") for frame in frames
        ),
        "parent_dirs": all(
            os.sep in str(frame.get("filename", "")) or "/" in str(frame.get("filename", ""))
            for frame in frames
        ),
        "abs_paths": all(
            os.path.isabs(str(frame.get("abs_path", ""))) for frame in frames
        ),
        "external_paths": all(
            os.path.isabs(str(frame.get("abs_path", "")))
            and "/" in str(frame.get("filename", ""))
            for frame in external_frames
            if not frame.get("in_app")
        ),
        "sdk_frames": all(
            not frame.get("in_app")
            for frame in sdk_frames
            if str(frame.get("module", "")).startswith("strelton.")
        ),
        "frame_limit": len(limited.get("frames", [])) == 1
        and bool(limited.get("frames_truncated")),
        "frame_guard": guarded.get("abs_path") == ""
        and guarded.get("lineno") is None
        and guarded.get("filename") == "",
        "cause": cause_snapshot.get("relation") == "cause"
        and str(cause_snapshot.get("chained", {}).get("type", "")).endswith("KeyError"),
        "suppressed": "chained" not in suppressed_snapshot
        and bool(suppressed_snapshot.get("suppressed_context")),
        "chain_limit": bool(limited_chain.get("chain_truncated")),
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
