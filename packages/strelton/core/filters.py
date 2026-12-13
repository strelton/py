import fnmatch
from dataclasses import dataclass
from typing import Any, Optional

_CONTROL_FLOW_TYPES = frozenset(
    {
        "KeyboardInterrupt",
        "SystemExit",
        "GeneratorExit",
        "CancelledError",
        "Cancelled",
    }
)
_FRAMEWORK_CONTROL_FLOW = frozenset(
    {
        "HTTPException",
        "Http404",
        "NotFound",
        "PermissionDenied",
        "BadRequest",
        "SuspiciousOperation",
        "DisallowedHost",
        "Redirect",
        "RedirectException",
        "ClientDisconnect",
        "WebSocketDisconnect",
    }
)
_MAX_ENTRIES = 128
_MAX_PATTERN = 256


class FilterError(ValueError):
    pass


@dataclass(frozen=True)
class FilterDecision:
    drop: bool
    reason: str = ""


class ErrorFilter:
    def __init__(
        self,
        entries: tuple[str, ...] = (),
        *,
        control_flow: str = "drop",
    ) -> None:
        if control_flow not in {"drop", "capture"}:
            raise FilterError("control_flow must be 'drop' or 'capture'")
        if len(entries) > _MAX_ENTRIES:
            raise FilterError(f"at most {_MAX_ENTRIES} ignore entries are allowed")
        self.control_flow = control_flow
        self.types: set[str] = set()
        self.modules: tuple[str, ...] = ()
        self.messages: tuple[str, ...] = ()
        modules: list[str] = []
        messages: list[str] = []
        for raw in entries:
            entry = raw.strip()
            if not entry:
                continue
            if len(entry) > _MAX_PATTERN:
                raise FilterError("ignore entry is too long")
            kind, separator, value = entry.partition(":")
            if separator:
                if not value:
                    raise FilterError(f"empty {kind} ignore entry")
                if kind == "type":
                    self.types.add(value)
                elif kind == "module":
                    modules.append(value)
                elif kind == "message":
                    messages.append(value)
                else:
                    raise FilterError(f"unknown ignore prefix {kind!r}")
            elif "*" in entry or "?" in entry:
                messages.append(entry)
            elif "." in entry:
                modules.append(entry)
            else:
                self.types.add(entry)
        self.modules = tuple(modules)
        self.messages = tuple(messages)

    @classmethod
    def from_config(cls, config: Any) -> "ErrorFilter":
        return cls(
            tuple(getattr(config, "ignore_errors", ())),
            control_flow=str(getattr(config, "control_flow", "drop")),
        )

    def classify(self, event: dict[str, Any]) -> FilterDecision:
        type_name = event.get("type")
        if not isinstance(type_name, str):
            type_name = ""
        simple = _simple_type(type_name)
        if (
            simple in _CONTROL_FLOW_TYPES
            or simple in _FRAMEWORK_CONTROL_FLOW
        ) and self.control_flow == "drop":
            return FilterDecision(True, "control_flow")
        for ignored in self.types:
            if type_name == ignored or simple == ignored:
                return FilterDecision(True, "exception_type")
        modules = _modules(event)
        for pattern in self.modules:
            for module in modules:
                if _module_matches(module, pattern):
                    return FilterDecision(True, "module")
        message = event.get("message")
        if isinstance(message, str):
            folded = message.casefold()
            for pattern in self.messages:
                if fnmatch.fnmatchcase(folded, pattern.casefold()):
                    return FilterDecision(True, "message")
        return FilterDecision(False)

    def prune_groups(self, event: dict[str, Any]) -> Optional[dict[str, Any]]:
        children = event.get("exceptions")
        if not isinstance(children, list):
            return event
        kept: list[dict[str, Any]] = []
        for child in children:
            if not isinstance(child, dict):
                continue
            if self.classify(child).drop:
                continue
            pruned = self.prune_groups(child)
            if pruned is not None:
                kept.append(pruned)
        if not kept:
            return None
        result = dict(event)
        result["exceptions"] = kept
        return result


def _simple_type(type_name: str) -> str:
    return type_name.rsplit(".", 1)[-1]


def _modules(event: dict[str, Any]) -> tuple[str, ...]:
    frames = event.get("frames")
    if not isinstance(frames, list):
        return ()
    in_app: list[str] = []
    other: list[str] = []
    for frame in frames:
        if not isinstance(frame, dict):
            continue
        module = frame.get("module")
        if not isinstance(module, str) or not module:
            continue
        if frame.get("in_app") is True:
            in_app.append(module)
        else:
            other.append(module)
    return tuple(in_app or other)


def _module_matches(module: str, pattern: str) -> bool:
    if "*" in pattern or "?" in pattern:
        return fnmatch.fnmatchcase(module, pattern)
    return module == pattern or module.startswith(pattern + ".")


__all__ = ["ErrorFilter", "FilterDecision", "FilterError"]
