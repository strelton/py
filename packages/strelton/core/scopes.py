import contextvars
import threading
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from typing import Any, Optional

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
        tags[str(key)[:200]] = value

    def set_tags(self, tags: Mapping[str, object]) -> None:
        for key, value in tags.items():
            self.set_tag(str(key), value)

    def set_context(self, key: str, value: Optional[dict[str, Any]]) -> None:
        contexts = self._frame.setdefault("contexts", {})
        if not isinstance(contexts, dict):
            contexts = {}
            self._frame["contexts"] = contexts
        if value is None:
            contexts.pop(str(key), None)
        else:
            contexts[str(key)[:200]] = dict(value)

    def set_extra(self, key: str, value: Any) -> None:
        extra = self._frame.setdefault("extra", {})
        if not isinstance(extra, dict):
            extra = {}
            self._frame["extra"] = extra
        extra[str(key)[:200]] = value

    def set_user(self, value: Optional[dict[str, Any]]) -> None:
        if value is None:
            self._frame.pop("user", None)
        else:
            self._frame["user"] = dict(value)

    def set_level(self, value: str) -> None:
        self._frame["level"] = str(value)[:32]

    def set_attribute(self, key: str, value: Any) -> None:
        attributes = self._frame.setdefault("attributes", {})
        if not isinstance(attributes, dict):
            attributes = {}
            self._frame["attributes"] = attributes
        attributes[str(key)[:200]] = value

    def set_attributes(self, attributes: Mapping[str, object]) -> None:
        for key, value in attributes.items():
            self.set_attribute(str(key), value)

    def remove_attribute(self, key: str) -> None:
        attributes = self._frame.get("attributes")
        if isinstance(attributes, dict):
            attributes.pop(str(key), None)

    def set_transaction_name(self, name: str, source: Optional[str] = None) -> None:
        self._frame["transaction"] = str(name)[:200]
        if source:
            self._frame["transaction_source"] = str(source)[:32]

    def add_attachment(
        self,
        attachment: Optional[dict[str, Any]] = None,
        **options: Any,
    ) -> None:
        item = dict(attachment or {})
        item.update(options)
        items = self._frame.setdefault("attachments", [])
        if isinstance(items, list):
            items.append(item)

    def set_fingerprint(self, fingerprint: Optional[list[str]]) -> None:
        if fingerprint is None:
            self._frame.pop("fingerprint", None)
        else:
            self._frame["fingerprint"] = [str(item)[:256] for item in fingerprint][:32]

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
        tags = self._frame.get("tags")
        if isinstance(tags, dict):
            merged_tags = dict(tags)
            merged_tags.update(event.get("tags") or {})
            event["tags"] = merged_tags
        contexts = self._frame.get("contexts")
        if isinstance(contexts, dict):
            merged_contexts = dict(contexts)
            merged_contexts.update(event.get("contexts") or {})
            event["contexts"] = merged_contexts
        extra = self._frame.get("extra")
        if isinstance(extra, dict):
            merged_extra = dict(extra)
            merged_extra.update(event.get("extra") or {})
            event["extra"] = merged_extra
        user = self._frame.get("user")
        if isinstance(user, dict):
            merged_user = dict(user)
            if isinstance(event.get("user"), dict):
                merged_user.update(event["user"])
            event["user"] = merged_user
        for key in ("level", "fingerprint", "transaction", "transaction_source"):
            if key in self._frame and key not in event:
                event[key] = self._frame[key]
        attributes = self._frame.get("attributes")
        if isinstance(attributes, dict):
            merged_attributes = dict(attributes)
            merged_attributes.update(event.get("attributes") or {})
            event["attributes"] = merged_attributes
        attachments = self._frame.get("attachments")
        if isinstance(attachments, list) and attachments:
            current = event.get("attachments")
            if not isinstance(current, list):
                current = []
                event["attachments"] = current
            current.extend(attachments)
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
        for key, value in values.items():
            if value is None:
                _global.pop(key, None)
            else:
                _global[key] = value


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


def merged() -> dict[str, Any]:
    result = global_values()
    for frame in _isolation.get():
        result.update(frame)
    for frame in _current.get():
        result.update(frame)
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
    return "".join(character for character in key.lower() if character.isalnum())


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
