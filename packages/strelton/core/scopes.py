import contextvars
import threading
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from typing import Any, Optional

from .safe_value import safe_items, safe_iter, safe_mapping, safe_text

_global: dict[str, Any] = {}
_global_lock = threading.Lock()
_current: contextvars.ContextVar[tuple[dict[str, Any], ...]] = contextvars.ContextVar(
    "strelton_current",
    default=(),
)
_isolation: contextvars.ContextVar[tuple[dict[str, Any], ...]] = contextvars.ContextVar(
    "strelton_isolation",
    default=(),
)
_IDENTIFIER_KEYS = frozenset(
    {
        "anonymousid",
        "deviceid",
        "distinctid",
        "email",
        "ip",
        "ipaddress",
        "requestid",
        "sessionid",
        "user",
        "userid",
    }
)


class Scope:
    def __init__(self, frame: dict[str, Any]) -> None:
        self._frame = frame

    def set_tag(self, key: str, value: Any) -> None:
        tags = self._frame.setdefault("tags", {})
        if not isinstance(tags, dict):
            tags = {}
            self._frame["tags"] = tags
        tags[safe_text(key, limit=200)] = value

    def set_tags(self, tags: Mapping[str, object]) -> None:
        for key, value in safe_items(tags):
            self.set_tag(safe_text(key), value)

    def set_context(self, key: str, value: Optional[dict[str, Any]]) -> None:
        contexts = self._frame.setdefault("contexts", {})
        if not isinstance(contexts, dict):
            contexts = {}
            self._frame["contexts"] = contexts
        name = safe_text(key, limit=200)
        if value is None:
            contexts.pop(name, None)
        else:
            contexts[name] = safe_mapping(value)

    def set_extra(self, key: str, value: Any) -> None:
        extra = self._frame.setdefault("extra", {})
        if not isinstance(extra, dict):
            extra = {}
            self._frame["extra"] = extra
        extra[safe_text(key, limit=200)] = value

    def set_user(self, value: Optional[dict[str, Any]]) -> None:
        if value is None:
            self._frame.pop("user", None)
        else:
            self._frame["user"] = safe_mapping(value)

    def set_level(self, value: str) -> None:
        self._frame["level"] = safe_text(value, limit=32)

    def set_attribute(self, key: str, value: Any) -> None:
        attributes = self._frame.setdefault("attributes", {})
        if not isinstance(attributes, dict):
            attributes = {}
            self._frame["attributes"] = attributes
        attributes[safe_text(key, limit=200)] = value

    def set_attributes(self, attributes: Mapping[str, object]) -> None:
        for key, value in safe_items(attributes):
            self.set_attribute(safe_text(key), value)

    def remove_attribute(self, key: str) -> None:
        attributes = self._frame.get("attributes")
        if isinstance(attributes, dict):
            attributes.pop(safe_text(key), None)

    def set_transaction_name(self, name: str, source: Optional[str] = None) -> None:
        self._frame["transaction"] = safe_text(name, limit=200)
        source_text = safe_text(source, limit=32)
        if source_text:
            self._frame["transaction_source"] = source_text

    def add_attachment(
        self,
        attachment: Optional[dict[str, Any]] = None,
        **options: Any,
    ) -> None:
        item = safe_mapping(attachment)
        item.update(options)
        items = self._frame.setdefault("attachments", [])
        if isinstance(items, list):
            items.append(item)

    def set_fingerprint(self, fingerprint: Optional[list[str]]) -> None:
        if fingerprint is None:
            self._frame.pop("fingerprint", None)
        else:
            self._frame["fingerprint"] = [
                safe_text(item, limit=256) for item in safe_iter(fingerprint)
            ][:32]

    @property
    def tags(self) -> dict[str, Any]:
        value = self._frame.get("tags")
        if not isinstance(value, dict):
            value = {}
            self._frame["tags"] = value
        return value

    @property
    def contexts(self) -> dict[str, Any]:
        value = self._frame.get("contexts")
        if not isinstance(value, dict):
            value = {}
            self._frame["contexts"] = value
        return value

    @property
    def extra(self) -> dict[str, Any]:
        value = self._frame.get("extra")
        if not isinstance(value, dict):
            value = {}
            self._frame["extra"] = value
        return value

    @property
    def user(self) -> dict[str, Any]:
        value = self._frame.get("user")
        if not isinstance(value, dict):
            value = {}
            self._frame["user"] = value
        return value

    @property
    def level(self) -> Optional[str]:
        value = self._frame.get("level")
        return value if isinstance(value, str) else None

    @property
    def transaction(self) -> Optional[str]:
        value = self._frame.get("transaction")
        return value if isinstance(value, str) else None

    @property
    def attributes(self) -> dict[str, Any]:
        value = self._frame.get("attributes")
        if not isinstance(value, dict):
            value = {}
            self._frame["attributes"] = value
        return value

    @property
    def fingerprint(self) -> list[str]:
        value = self._frame.get("fingerprint")
        return value if isinstance(value, list) else []

    @property
    def attachments(self) -> list[dict[str, Any]]:
        value = self._frame.get("attachments")
        return value if isinstance(value, list) else []

    def clear(self) -> None:
        self._frame.clear()

    def apply_to_event(self, event: dict[str, Any]) -> dict[str, Any]:
        try:
            tags = self._frame.get("tags")
            if isinstance(tags, dict):
                merged_tags = safe_mapping(tags)
                merged_tags.update(safe_mapping(event.get("tags")))
                event["tags"] = merged_tags
            contexts = self._frame.get("contexts")
            if isinstance(contexts, dict):
                merged_contexts = safe_mapping(contexts)
                merged_contexts.update(safe_mapping(event.get("contexts")))
                event["contexts"] = merged_contexts
            extra = self._frame.get("extra")
            if isinstance(extra, dict):
                merged_extra = safe_mapping(extra)
                merged_extra.update(safe_mapping(event.get("extra")))
                event["extra"] = merged_extra
            user = self._frame.get("user")
            if isinstance(user, dict):
                merged_user = safe_mapping(user)
                event_user = event.get("user")
                if isinstance(event_user, dict):
                    merged_user.update(safe_mapping(event_user))
                event["user"] = merged_user
            for key in ("level", "fingerprint", "transaction", "transaction_source"):
                if key in self._frame and key not in event:
                    event[key] = self._frame[key]
            attributes = self._frame.get("attributes")
            if isinstance(attributes, dict):
                merged_attributes = safe_mapping(attributes)
                merged_attributes.update(safe_mapping(event.get("attributes")))
                event["attributes"] = merged_attributes
            attachments = self._frame.get("attachments")
            if isinstance(attachments, list) and attachments:
                current = event.get("attachments")
                if not isinstance(current, list):
                    current = []
                    event["attachments"] = current
                current.extend(attachments)
        except Exception:
            return event
        return event


def _current_frame() -> dict[str, Any]:
    frames = _current.get()
    if frames:
        return frames[-1]
    return _isolation_frame()


def _isolation_frame() -> dict[str, Any]:
    frames = _isolation.get()
    if frames:
        return frames[-1]
    frame: dict[str, Any] = {}
    _isolation.set((frame,))
    return frame


def current_scope() -> Scope:
    return Scope(_current_frame())


def global_scope() -> Scope:
    return Scope(_global)


def isolation_scope() -> Scope:
    return Scope(_isolation_frame())


def configure_global(values: Mapping[str, Any]) -> None:
    with _global_lock:
        for key, value in safe_items(values):
            name = safe_text(key)
            if value is None:
                _global.pop(name, None)
            else:
                _global[name] = value


def clear_global() -> None:
    with _global_lock:
        _global.clear()


def global_values() -> dict[str, Any]:
    with _global_lock:
        return dict(_global)


@contextmanager
def scope(**values: Any) -> Iterator[None]:
    frames = _current.get()
    token = _current.set((*frames, dict(values)))
    try:
        yield
    finally:
        _current.reset(token)


@contextmanager
def isolation(**values: Any) -> Iterator[None]:
    frames = _isolation.get()
    token = _isolation.set((*frames, dict(values)))
    try:
        yield
    finally:
        _isolation.reset(token)


_MERGED_DICTS = frozenset({"tags", "contexts", "extra", "attributes"})


def _merge_frame(result: dict[str, Any], frame: Mapping[str, Any]) -> None:
    for key, value in frame.items():
        if key in _MERGED_DICTS and isinstance(value, Mapping):
            existing = result.get(key)
            merged = dict(existing) if isinstance(existing, Mapping) else {}
            merged.update(value)
            result[key] = merged
        else:
            result[key] = value


def merged() -> dict[str, Any]:
    isolation_frames = _isolation.get()
    current_frames = _current.get()
    if not _global and not isolation_frames and not current_frames:
        return {}
    result = global_values()
    for frame in isolation_frames:
        _merge_frame(result, frame)
    for frame in current_frames:
        _merge_frame(result, frame)
    return result


def snapshot() -> contextvars.Context:
    return contextvars.copy_context()


def clear_identifiers() -> None:
    with _global_lock:
        for key in list(_global):
            if _normalize_key(key) in _IDENTIFIER_KEYS:
                _global.pop(key, None)
    for variable in (_current, _isolation):
        frames = variable.get()
        variable.set(tuple(_clean_frame(frame) for frame in frames))


def _clean_frame(frame: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value
        for key, value in frame.items()
        if _normalize_key(key) not in _IDENTIFIER_KEYS
    }


def _normalize_key(key: Any) -> str:
    if not isinstance(key, str):
        return ""
    text = safe_text(key)
    return "".join(character for character in text.lower() if character.isalnum())


def run_in_context(
    context: contextvars.Context,
    func: Callable[..., Any],
    *args: Any,
    **kwargs: Any,
) -> Any:
    return context.run(func, *args, **kwargs)


__all__ = [
    "Scope",
    "clear_global",
    "clear_identifiers",
    "configure_global",
    "current_scope",
    "global_scope",
    "global_values",
    "isolation",
    "isolation_scope",
    "merged",
    "run_in_context",
    "scope",
    "snapshot",
]
