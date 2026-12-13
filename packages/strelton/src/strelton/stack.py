import os
import re
import sysconfig
import traceback
from collections.abc import Iterable
from typing import Any, Optional

from .safe_value import DEFAULT_POLICY, SafeValuePolicy, sanitize

DEFAULT_MAX_FRAMES = 50
DEFAULT_MAX_CHAIN = 8

_ADDRESS = re.compile(r"0x[0-9a-fA-F]+")
_UUID = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
_LONG_HEX = re.compile(r"\b[0-9a-fA-F]{16,}\b")
_WHITESPACE = re.compile(r"\s+")
_SDK_ROOT = os.path.dirname(os.path.abspath(__file__))


def _external_roots() -> tuple[str, ...]:
    paths = sysconfig.get_paths()
    return tuple(
        paths[key] for key in ("purelib", "platlib", "stdlib") if paths.get(key)
    )


_EXTERNAL_ROOTS = _external_roots()


def normalize_message(text: str, max_length: int = 1024) -> str:
    normalized = _UUID.sub("<uuid>", text)
    normalized = _ADDRESS.sub("0x?", normalized)
    normalized = _LONG_HEX.sub("<hex>", normalized)
    normalized = _WHITESPACE.sub(" ", normalized).strip()
    if len(normalized) > max_length:
        normalized = normalized[:max_length] + "...[truncated]"
    return normalized


def capture_exception(
    exc: BaseException,
    roots: Optional[Iterable[str]] = None,
    max_frames: int = DEFAULT_MAX_FRAMES,
    max_chain: int = DEFAULT_MAX_CHAIN,
    policy: Optional[SafeValuePolicy] = None,
) -> dict[str, Any]:
    active = policy if policy is not None else DEFAULT_POLICY
    resolved = _resolve_roots(roots)
    return _snapshot(
        exc,
        resolved,
        max(1, max_frames),
        max(1, max_chain),
        active,
        0,
    )


def _resolve_roots(roots: Optional[Iterable[str]]) -> tuple[str, ...]:
    if roots is None:
        return (os.path.abspath(os.getcwd()),)
    return tuple(os.path.abspath(root) for root in roots)


def _snapshot(
    exc: BaseException,
    roots: tuple[str, ...],
    max_frames: int,
    max_chain: int,
    policy: SafeValuePolicy,
    depth: int,
) -> dict[str, Any]:
    type_name, message = _safe_type_and_message(exc, policy)
    frames, frames_truncated = _frames(exc, roots, max_frames)
    try:
        suppressed = bool(exc.__suppress_context__)
    except Exception:
        suppressed = False
    result: dict[str, Any] = {
        "type": type_name,
        "message": message,
        "frames": frames,
        "frames_truncated": frames_truncated,
        "suppressed_context": suppressed,
    }
    if depth >= max_chain:
        result["chain_truncated"] = True
        return result
    cause = _get_exception_attr(exc, "__cause__")
    context = _get_exception_attr(exc, "__context__")
    relation = ""
    chained: Optional[BaseException] = None
    if cause is not None:
        relation = "cause"
        chained = cause
    elif context is not None and not suppressed:
        relation = "context"
        chained = context
    if chained is not None:
        if depth + 1 >= max_chain:
            result["chain_truncated"] = True
        else:
            result["relation"] = relation
            result["chained"] = _snapshot(
                chained,
                roots,
                max_frames,
                max_chain,
                policy,
                depth + 1,
            )
    return result


def _safe_type_and_message(
    exc: BaseException,
    policy: SafeValuePolicy,
) -> tuple[str, str]:
    snapshot = sanitize(exc, policy)
    if not isinstance(snapshot, dict):
        return "unavailable", ""
    type_name = snapshot.get("__type__", "")
    message = snapshot.get("message", "")
    if not isinstance(type_name, str):
        type_name = "unavailable"
    if not isinstance(message, str):
        message = ""
    return type_name, normalize_message(message, policy.max_string)


def _frames(
    exc: BaseException,
    roots: tuple[str, ...],
    max_frames: int,
) -> tuple[list[dict[str, Any]], bool]:
    frames: list[dict[str, Any]] = []
    truncated = False
    try:
        tb = exc.__traceback__
    except Exception:
        tb = None
    for frame, lineno in traceback.walk_tb(tb):
        if len(frames) >= max_frames:
            truncated = True
            break
        frames.append(_frame_info(frame, lineno, roots))
    return frames, truncated


def _frame_info(frame: Any, lineno: int, roots: tuple[str, ...]) -> dict[str, Any]:
    code = frame.f_code
    filename = code.co_filename
    if not isinstance(filename, str):
        filename = ""
    abs_path = os.path.abspath(filename) if filename else ""
    module = frame.f_globals.get("__name__", "")
    if not isinstance(module, str) or not module:
        module = _module_from_path(filename)
    in_app = _is_in_app(abs_path, roots) if abs_path else False
    function = code.co_name
    if not isinstance(function, str):
        function = ""
    return {
        "module": module,
        "function": function,
        "filename": _normalize_filename(abs_path, roots, in_app) if abs_path else "",
        "lineno": int(lineno),
        "in_app": in_app,
    }


def _module_from_path(filename: str) -> str:
    base = os.path.basename(filename)
    if base == "__init__.py":
        return os.path.basename(os.path.dirname(filename))
    if base.endswith(".py"):
        return base[:-3]
    return base


def _is_in_app(abs_path: str, roots: tuple[str, ...]) -> bool:
    if not any(_is_under(abs_path, root) for root in roots):
        return False
    if _is_under(abs_path, _SDK_ROOT):
        return False
    return all(not _is_under(abs_path, base) for base in _EXTERNAL_ROOTS)


def _normalize_filename(abs_path: str, roots: tuple[str, ...], in_app: bool) -> str:
    if in_app:
        for root in roots:
            if _is_under(abs_path, root):
                return os.path.relpath(abs_path, root).replace(os.sep, "/")
    return os.path.basename(abs_path)


def _is_under(path: str, base: str) -> bool:
    if not base:
        return False
    try:
        return os.path.commonpath([path, base]) == base
    except ValueError:
        return False


def _get_exception_attr(exc: BaseException, name: str) -> Optional[BaseException]:
    try:
        value = getattr(exc, name)
    except Exception:
        return None
    return value if isinstance(value, BaseException) else None


__all__ = [
    "DEFAULT_MAX_CHAIN",
    "DEFAULT_MAX_FRAMES",
    "capture_exception",
    "normalize_message",
]
