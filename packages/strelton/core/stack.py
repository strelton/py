import builtins
import fnmatch
import os
import re
import sysconfig
import threading
import time
import traceback
from collections.abc import Iterable
from functools import lru_cache
from typing import Any, Optional

from .safe_value import DEFAULT_POLICY, SafeValuePolicy, safe_text, sanitize

DEFAULT_MAX_FRAMES = 50
DEFAULT_MAX_CHAIN = 8
DEFAULT_MAX_GROUP_CHILDREN = 10
DEFAULT_MAX_GROUP_TOTAL = 24
DEFAULT_MAX_NOTES = 16
_NOTE_LIMIT = 512

_ADDRESS = re.compile(r"0x[0-9a-fA-F]+")
_UUID = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
_LONG_HEX = re.compile(r"\b[0-9a-fA-F]{16,}\b")
_NUMBER = re.compile(r"\b\d+(?:\.\d+)?\b")
_OPAQUE_ID = re.compile(r"\b(?=[A-Za-z0-9_-]{12,}\b)(?=[A-Za-z0-9_-]*\d)[A-Za-z0-9_-]+\b")
_WHITESPACE = re.compile(r"\s+")
_SDK_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _external_roots() -> tuple[str, ...]:
    paths = sysconfig.get_paths()
    return tuple(paths[key] for key in ("purelib", "platlib", "stdlib") if paths.get(key))


_EXTERNAL_ROOTS = _external_roots()

_CAPTURE_SOURCE = False
_CAPTURE_LOCALS = False
_LOCALS_ALLOWLIST: tuple[str, ...] = ()
_ROOT_LOCK = threading.Lock()
_ROOT_CACHE: Optional[tuple[float, str]] = None
_ROOT_TTL = 60.0
_OWNERS_RULES: dict[str, tuple[tuple[str, tuple[str, ...]], ...]] = {}


def _default_root() -> str:
    global _ROOT_CACHE
    cached = _ROOT_CACHE
    now = time.monotonic()
    if cached is not None and now - cached[0] < _ROOT_TTL:
        return cached[1]
    with _ROOT_LOCK:
        cached = _ROOT_CACHE
        now = time.monotonic()
        if cached is None or now - cached[0] >= _ROOT_TTL:
            cached = (now, os.path.abspath(os.getcwd()))
            _ROOT_CACHE = cached
        return cached[1]


_ABS_CACHE: dict[tuple[str, str], str] = {}


def _absolute_path(path: str) -> str:
    if os.path.isabs(path):
        return path
    key = (_default_root(), path)
    cached = _ABS_CACHE.get(key)
    if cached is not None:
        return cached
    value = os.path.abspath(path)
    if len(_ABS_CACHE) >= 2048:
        _ABS_CACHE.clear()
    _ABS_CACHE[key] = value
    return value


def normalize_message(text: str, max_length: int = 1024) -> str:
    text = safe_text(text)
    normalized = text[: max_length + 128] if len(text) > max_length + 128 else text
    if "-" in normalized:
        normalized = _UUID.sub("<uuid>", normalized)
    if "0x" in normalized:
        normalized = _ADDRESS.sub("0x?", normalized)
    if len(normalized) >= 16:
        normalized = _LONG_HEX.sub("<hex>", normalized)
    if any(marker in normalized for marker in ("\n", "\r", "\t", "\v", "\f", "  ")):
        normalized = _WHITESPACE.sub(" ", normalized)
    normalized = normalized.strip()
    if len(normalized) > max_length:
        normalized = normalized[:max_length] + "...[truncated]"
    return normalized


def normalize_fingerprint_message(text: str, max_length: int = 1024) -> str:
    normalized = normalize_message(text, max_length)
    normalized = _NUMBER.sub("<num>", normalized)
    normalized = _OPAQUE_ID.sub("<id>", normalized)
    return normalized.replace("<uuid>", "<id>").replace("<hex>", "<id>")


def capture_exception(
    exc: BaseException,
    roots: Optional[Iterable[str]] = None,
    max_frames: int = DEFAULT_MAX_FRAMES,
    max_chain: int = DEFAULT_MAX_CHAIN,
    policy: Optional[SafeValuePolicy] = None,
    max_group_children: int = DEFAULT_MAX_GROUP_CHILDREN,
    max_group_total: int = DEFAULT_MAX_GROUP_TOTAL,
    max_notes: int = DEFAULT_MAX_NOTES,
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
        max(1, max_group_children),
        [max(1, max_group_total)],
        set(),
        max(0, max_notes),
    )


def _resolve_roots(roots: Optional[Iterable[str]]) -> tuple[str, ...]:
    if roots is None:
        return (_default_root(),)
    return tuple(_absolute_path(root) for root in roots)


def _snapshot(
    exc: BaseException,
    roots: tuple[str, ...],
    max_frames: int,
    max_chain: int,
    policy: SafeValuePolicy,
    depth: int,
    max_group_children: int,
    group_budget: list[int],
    active: set[int],
    max_notes: int,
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
    notes, notes_truncated = _notes(exc, policy, max_notes)
    if notes:
        result["notes"] = notes
    if notes_truncated:
        result["notes_truncated"] = True
    if id(exc) in active:
        result["cycle"] = True
        return result
    active.add(id(exc))
    try:
        if depth >= max_chain:
            result["chain_truncated"] = True
            return result
        children = _group_children(exc)
        if children is not None:
            selected = children[:max_group_children]
            exceptions: list[dict[str, Any]] = []
            truncated = len(children) > len(selected)
            for child in selected:
                if group_budget[0] <= 0:
                    truncated = True
                    break
                group_budget[0] -= 1
                exceptions.append(
                    _snapshot(
                        child,
                        roots,
                        max_frames,
                        max_chain,
                        policy,
                        depth + 1,
                        max_group_children,
                        group_budget,
                        active,
                        max_notes,
                    )
                )
            if exceptions:
                result["exceptions"] = exceptions
            if truncated:
                result["exceptions_truncated"] = True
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
                    max_group_children,
                    group_budget,
                    active,
                    max_notes,
                )
        return result
    finally:
        active.discard(id(exc))


def _safe_type_and_message(
    exc: BaseException,
    policy: SafeValuePolicy,
) -> tuple[str, str]:
    if _is_group(exc):
        message = _group_message(exc)
        return _type_name(type(exc)), normalize_message(message, policy.max_string)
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


def _group_type() -> Optional[type[BaseException]]:
    candidate = getattr(builtins, "BaseExceptionGroup", None)
    return candidate if isinstance(candidate, type) else None


def _is_group(exc: BaseException) -> bool:
    group_type = _group_type()
    return group_type is not None and isinstance(exc, group_type)


def _group_children(exc: BaseException) -> Optional[tuple[BaseException, ...]]:
    if not _is_group(exc):
        return None
    try:
        raw = getattr(exc, "exceptions", None)
    except Exception:
        return ()
    if not isinstance(raw, (list, tuple)):
        return ()
    return tuple(item for item in raw if isinstance(item, BaseException))


def _group_message(exc: BaseException) -> str:
    try:
        value = getattr(exc, "message", "")
    except Exception:
        return ""
    return value if isinstance(value, str) else ""


def _notes(
    exc: BaseException,
    policy: SafeValuePolicy,
    max_notes: int,
) -> tuple[list[str], bool]:
    try:
        raw = getattr(exc, "__notes__", None)
    except Exception:
        return [], False
    if not isinstance(raw, (list, tuple)):
        return [], False
    notes: list[str] = []
    limit = min(policy.max_string, _NOTE_LIMIT)
    for item in raw[:max_notes]:
        if isinstance(item, str):
            notes.append(normalize_message(item, limit))
    return notes, len(raw) > max_notes


def _type_name(tp: type[BaseException]) -> str:
    try:
        module = tp.__module__
        qualname = tp.__qualname__
    except Exception:
        return "unavailable"
    if isinstance(module, str) and module and module != "builtins":
        return f"{module}.{qualname}"
    return qualname if isinstance(qualname, str) else "unavailable"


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
    abs_path = _absolute_path(filename) if filename else ""
    module = frame.f_globals.get("__name__", "")
    if not isinstance(module, str) or not module:
        module = _module_from_path(filename)
    in_app = _is_in_app(abs_path, roots) if abs_path else False
    function = code.co_name
    if not isinstance(function, str):
        function = ""
    result = {
        "module": module,
        "function": function,
        "filename": _normalize_filename(abs_path, roots, in_app) if abs_path else "",
        "abs_path": abs_path,
        "lineno": int(lineno),
        "in_app": in_app,
    }
    if abs_path and _CAPTURE_SOURCE:
        result.update(_source_context(abs_path, int(lineno)))
    if in_app:
        owners = _owners_for(abs_path, roots)
        if owners:
            result["owners"] = list(owners)
    if _CAPTURE_LOCALS:
        allowlist = _LOCALS_ALLOWLIST
        raw = dict(frame.f_locals)
        if allowlist:
            raw = {key: raw[key] for key in allowlist if key in raw}
        captured = sanitize(raw)
        if isinstance(captured, dict):
            result["locals"] = dict(list(captured.items())[:50])
    return result


def configure_capture(
    *,
    source_context: bool = False,
    capture_locals: bool = False,
    allowlist: Iterable[str] = (),
) -> None:
    global _CAPTURE_SOURCE, _CAPTURE_LOCALS, _LOCALS_ALLOWLIST
    _CAPTURE_SOURCE = bool(source_context)
    _CAPTURE_LOCALS = bool(capture_locals)
    _LOCALS_ALLOWLIST = tuple(str(name) for name in allowlist)


def _truthy(value: Any) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


@lru_cache(maxsize=64)
def _source_lines(filename: str, mtime_ns: int, size: int) -> tuple[str, ...]:
    try:
        with open(filename, encoding="utf-8", errors="replace") as handle:
            return tuple(handle.readlines())
    except OSError:
        return ()


def _source_context(filename: str, lineno: int) -> dict[str, Any]:
    try:
        stat = os.stat(filename)
    except OSError:
        return {}
    lines = _source_lines(filename, stat.st_mtime_ns, stat.st_size)
    if not lines:
        return {}
    index = min(max(lineno - 1, 0), len(lines) - 1)
    before = [line.rstrip("\n")[:400] for line in lines[max(0, index - 5) : index]]
    after = [line.rstrip("\n")[:400] for line in lines[index + 1 : index + 6]]
    return {
        "context_line": lines[index].rstrip("\n")[:400],
        "pre_context": before,
        "post_context": after,
    }


def _module_from_path(filename: str) -> str:
    base = os.path.basename(filename)
    if base == "__init__.py":
        return os.path.basename(os.path.dirname(filename))
    if base.endswith(".py"):
        return base[:-3]
    return base


def _owners_for(abs_path: str, roots: tuple[str, ...]) -> tuple[str, ...]:
    for root in roots:
        if not _is_under(abs_path, root):
            continue
        rules = _owners_rules(root)
        relative = os.path.relpath(abs_path, root).replace(os.sep, "/")
        owners: tuple[str, ...] = ()
        for pattern, candidates in rules:
            if fnmatch.fnmatch(relative, pattern.lstrip("/")) or fnmatch.fnmatch(
                "/" + relative, pattern
            ):
                owners = candidates
        return owners
    return ()


def _owners_rules(root: str) -> tuple[tuple[str, tuple[str, ...]], ...]:
    cached = _OWNERS_RULES.get(root)
    if cached is not None:
        return cached
    rules: list[tuple[str, tuple[str, ...]]] = []
    for candidate in (
        os.path.join(root, ".github", "CODEOWNERS"),
        os.path.join(root, "CODEOWNERS"),
        os.path.join(root, "docs", "CODEOWNERS"),
    ):
        try:
            with open(candidate, encoding="utf-8", errors="replace") as handle:
                lines = handle.readlines()
        except OSError:
            continue
        for line in lines:
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            parts = stripped.split()
            if len(parts) >= 2:
                rules.append((parts[0], tuple(parts[1:])))
        break
    value = tuple(rules)
    _OWNERS_RULES[root] = value
    return value


@lru_cache(maxsize=2048)
def _is_in_app(abs_path: str, roots: tuple[str, ...]) -> bool:
    if not any(_is_under(abs_path, root) for root in roots):
        return False
    if _is_under(abs_path, _SDK_ROOT):
        return False
    return all(not _is_under(abs_path, base) for base in _EXTERNAL_ROOTS)


@lru_cache(maxsize=2048)
def _normalize_filename(abs_path: str, roots: tuple[str, ...], in_app: bool) -> str:
    if in_app:
        for root in roots:
            if _is_under(abs_path, root):
                return os.path.relpath(abs_path, root).replace(os.sep, "/")
    return abs_path.replace(os.sep, "/")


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
    "DEFAULT_MAX_GROUP_CHILDREN",
    "DEFAULT_MAX_GROUP_TOTAL",
    "DEFAULT_MAX_NOTES",
    "capture_exception",
    "configure_capture",
    "normalize_fingerprint_message",
    "normalize_message",
]
