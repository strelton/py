import datetime
import decimal
import enum
import time
import uuid
from collections.abc import Callable
from typing import Any, Optional

_KEY_STRING_LIMIT = 256
_REPRESENTER_BUDGET_SECONDS = 0.05
_CONTAINER_TYPES: tuple[Any, ...] = (list, tuple, dict, set, frozenset, str, bytes, bytearray)


class SafeValuePolicy:
    max_depth: int
    max_items: int
    max_total: int
    max_string: int
    denylist: frozenset[str]

    def __init__(
        self,
        max_depth: int = 6,
        max_items: int = 100,
        max_total: int = 1000,
        max_string: int = 1024,
        denylist: Optional[frozenset[str]] = None,
    ) -> None:
        self.max_depth = max(0, max_depth)
        self.max_items = max(1, max_items)
        self.max_total = max(1, max_total)
        self.max_string = max(1, max_string)
        self.denylist = (
            frozenset(item.lower() for item in denylist)
            if denylist is not None
            else frozenset()
        )


DEFAULT_POLICY = SafeValuePolicy()

_REPRESENTERS: dict[type[Any], Callable[[Any], Any]] = {}


class _Budget:
    remaining: int
    seen: set[int]

    def __init__(self, max_total: int) -> None:
        self.remaining = max_total
        self.seen = set()


def register_representer(tp: type[Any], func: Callable[[Any], Any]) -> None:
    _REPRESENTERS[tp] = func


def sanitize(value: Any, policy: Optional[SafeValuePolicy] = None) -> Any:
    active = policy if policy is not None else DEFAULT_POLICY
    budget = _Budget(active.max_total)
    try:
        return _sanitize(value, active, budget, 0)
    except Exception:
        return {"__type__": "unavailable"}


def _sanitize(value: Any, policy: SafeValuePolicy, budget: _Budget, depth: int) -> Any:
    budget.remaining -= 1
    if budget.remaining < 0:
        return {"__truncated__": "total"}
    if depth > policy.max_depth:
        return {"__truncated__": "depth"}
    tp = type(value)
    if value is None or tp is bool or tp is int:
        return value
    if tp is float:
        return _safe_float(value)
    if tp is complex:
        return {
            "__type__": "complex",
            "real": _safe_float(value.real),
            "imag": _safe_float(value.imag),
        }
    if tp is str:
        return _truncate(value, policy.max_string)
    if tp is bytes or tp is bytearray:
        return {"__type__": tp.__name__, "length": len(value)}
    if _is_subclass(tp, datetime.datetime):
        return {"__type__": "datetime", "iso": datetime.datetime.isoformat(value)}
    if _is_subclass(tp, datetime.date):
        return {"__type__": "date", "iso": datetime.date.isoformat(value)}
    if _is_subclass(tp, datetime.time):
        return {"__type__": "time", "iso": datetime.time.isoformat(value)}
    if _is_subclass(tp, datetime.timedelta):
        seconds = datetime.timedelta.total_seconds(value)
        return {"__type__": "timedelta", "seconds": seconds}
    if _is_subclass(tp, decimal.Decimal):
        return {"__type__": "decimal", "value": decimal.Decimal.__str__(value)}
    if _is_subclass(tp, uuid.UUID):
        return {"__type__": "uuid", "value": uuid.UUID.__str__(value)}
    if _is_subclass(tp, enum.Enum):
        return {"__type__": _type_name(tp), "name": _enum_name(value)}
    if _is_subclass(tp, BaseException):
        return _sanitize_exception(value, policy, budget, depth)
    representer = _lookup_representer(tp)
    if representer is not None:
        return _run_representer(representer, value, policy, budget, depth)
    if _is_subclass(tp, dict):
        return _sanitize_dict(value, policy, budget, depth)
    if _is_subclass(tp, (list, tuple)):
        return _sanitize_sequence(value, tp, policy, budget, depth)
    if _is_subclass(tp, (set, frozenset)):
        return _sanitize_set(value, tp, policy, budget, depth)
    return _describe(value, tp)


def _safe_float(value: float) -> Any:
    if value != value or value == float("inf") or value == float("-inf"):
        return {"__type__": "float", "value": str(value)}
    return value


def _sanitize_dict(value: Any, policy: SafeValuePolicy, budget: _Budget, depth: int) -> Any:
    if id(value) in budget.seen:
        return {"__truncated__": "cycle"}
    budget.seen.add(id(value))
    result: dict[str, Any] = {}
    try:
        for index, (key, item) in enumerate(dict.items(value)):
            if index >= policy.max_items:
                result["__truncated__"] = "items"
                break
            safe_key = _sanitize_key(key)
            if safe_key.lower() in policy.denylist:
                result[safe_key] = "[Filtered]"
            else:
                result[safe_key] = _sanitize(item, policy, budget, depth + 1)
    finally:
        budget.seen.discard(id(value))
    return result


def _sanitize_sequence(
    value: Any,
    tp: type,
    policy: SafeValuePolicy,
    budget: _Budget,
    depth: int,
) -> list[Any]:
    if id(value) in budget.seen:
        return [{"__truncated__": "cycle"}]
    budget.seen.add(id(value))
    result: list[Any] = []
    try:
        iterator = list.__iter__(value) if _is_subclass(tp, list) else tuple.__iter__(value)
        for index, item in enumerate(iterator):
            if index >= policy.max_items:
                result.append({"__truncated__": "items"})
                break
            result.append(_sanitize(item, policy, budget, depth + 1))
    finally:
        budget.seen.discard(id(value))
    return result


def _sanitize_set(
    value: Any,
    tp: type,
    policy: SafeValuePolicy,
    budget: _Budget,
    depth: int,
) -> list[Any]:
    if id(value) in budget.seen:
        return [{"__truncated__": "cycle"}]
    budget.seen.add(id(value))
    result: list[Any] = []
    try:
        iterator = set.__iter__(value) if _is_subclass(tp, set) else frozenset.__iter__(value)
        for index, item in enumerate(iterator):
            if index >= policy.max_items:
                result.append({"__truncated__": "items"})
                break
            result.append(_sanitize(item, policy, budget, depth + 1))
    finally:
        budget.seen.discard(id(value))
    return result


def _sanitize_key(key: Any) -> str:
    tp = type(key)
    if tp is str:
        text = key
    elif key is None:
        text = "null"
    elif tp is bool:
        text = "true" if key else "false"
    elif tp is int or tp is float:
        text = str(key)
    else:
        text = f"<{_type_name(tp)}>"
    return _truncate(text, _KEY_STRING_LIMIT)


def _sanitize_exception(
    value: BaseException,
    policy: SafeValuePolicy,
    budget: _Budget,
    depth: int,
) -> dict[str, Any]:
    tp = type(value)
    message = ""
    try:
        raw_args = value.args
    except Exception:
        raw_args = ()
    safe_args = [_sanitize(argument, policy, budget, depth + 1) for argument in raw_args]
    if all(_is_plain(argument) for argument in safe_args):
        message = " ".join(str(argument) for argument in safe_args)
    return {
        "__type__": _type_name(tp),
        "message": _truncate(message, policy.max_string),
    }


def _is_plain(value: Any) -> bool:
    tp = type(value)
    return value is None or tp is bool or tp is int or tp is float or tp is str


def _describe(value: Any, tp: type) -> dict[str, Any]:
    result: dict[str, Any] = {"__type__": _type_name(tp)}
    length = _safe_len(value, tp)
    if length is not None:
        result["length"] = length
    return result


def _safe_len(value: Any, tp: type) -> Optional[int]:
    for base in _CONTAINER_TYPES:
        if _is_subclass(tp, base):
            try:
                length = base.__len__(value)
                return int(length)
            except Exception:
                return None
    return None


def _run_representer(
    func: Callable[[Any], Any],
    value: Any,
    policy: SafeValuePolicy,
    budget: _Budget,
    depth: int,
) -> Any:
    start = time.perf_counter()
    try:
        produced = func(value)
    except Exception:
        return {"__type__": _type_name(type(value)), "__representer__": "error"}
    elapsed = time.perf_counter() - start
    if elapsed > _REPRESENTER_BUDGET_SECONDS:
        return {"__type__": _type_name(type(value)), "__representer__": "budget"}
    return _sanitize(produced, policy, budget, depth + 1)


def _lookup_representer(tp: type) -> Optional[Callable[[Any], Any]]:
    try:
        mro = type.__getattribute__(tp, "__mro__")
    except Exception:
        return None
    for base in mro:
        representer = _REPRESENTERS.get(base)
        if representer is not None:
            return representer
    return None


def _enum_name(value: Any) -> str:
    try:
        name = value.name
    except Exception:
        return ""
    if type(name) is str:
        return str(name)
    return ""


def _type_name(tp: type) -> str:
    try:
        module = type.__getattribute__(tp, "__module__")
    except Exception:
        module = ""
    try:
        qualname = type.__getattribute__(tp, "__qualname__")
    except Exception:
        qualname = "object"
    if not isinstance(module, str):
        module = ""
    if not isinstance(qualname, str):
        qualname = "object"
    if module and module != "builtins":
        return f"{module}.{qualname}"
    return qualname


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + "...[truncated]"


def _is_subclass(tp: type, base: Any) -> bool:
    try:
        return issubclass(tp, base)
    except Exception:
        return False


def safe_text(value: Any, default: str = "", limit: Optional[int] = None) -> str:
    if value is None:
        return default
    try:
        if type(value) is str:
            text = value
        elif isinstance(value, str):
            text = str.__str__(value)
        elif isinstance(value, (bytes, bytearray)):
            text = bytes(value).decode("utf-8", "replace")
        else:
            text = str(value)
    except Exception:
        return default
    if limit is not None and len(text) > limit:
        return text[:limit]
    return text


def safe_bool(value: Any, default: bool = False) -> bool:
    try:
        return bool(value)
    except Exception:
        return default


def safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default


def safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except Exception:
        return default


def safe_mapping(value: Any) -> dict[Any, Any]:
    try:
        if isinstance(value, dict):
            return dict(dict.items(value))
        return dict(value)
    except Exception:
        return {}


def safe_items(value: Any) -> list[tuple[Any, Any]]:
    try:
        if isinstance(value, dict):
            return list(dict.items(value))
        return list(value.items())
    except Exception:
        return []


def safe_iter(value: Any) -> list[Any]:
    try:
        return list(value)
    except Exception:
        return []


__all__ = [
    "DEFAULT_POLICY",
    "SafeValuePolicy",
    "register_representer",
    "safe_bool",
    "safe_float",
    "safe_int",
    "safe_items",
    "safe_iter",
    "safe_mapping",
    "safe_text",
    "sanitize",
]
