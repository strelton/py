import builtins
import json
import sys
from typing import Any

import strelton
from strelton.filters import ErrorFilter
from strelton.stack import capture_exception


def _group(message: str, children: list[BaseException]) -> Any:
    factory = getattr(builtins, "ExceptionGroup", None)
    if factory is None:
        raise RuntimeError("ExceptionGroup requires Python 3.11")
    return factory(message, children)


def _base_group(message: str, children: list[BaseException]) -> Any:
    factory = getattr(builtins, "BaseExceptionGroup", None)
    if factory is None:
        raise RuntimeError("BaseExceptionGroup requires Python 3.11")
    return factory(message, children)


def _cyclic_group() -> Any:
    base = getattr(builtins, "ExceptionGroup", None)
    if base is None:
        raise RuntimeError("ExceptionGroup requires Python 3.11")

    def exceptions(self: Any) -> tuple[BaseException, ...]:
        return (self,)

    cls = type("CyclicGroup", (base,), {"exceptions": property(exceptions)})
    return cls("cycle", [ValueError("child")])


def _except_star_group() -> Any:
    if sys.version_info < (3, 11):
        return None
    namespace: dict[str, Any] = {}
    exec(
        """
def build():
    result = None
    try:
        raise ExceptionGroup("g", [ValueError("a"), TypeError("b")])
    except* ValueError as eg:
        result = ExceptionGroup("wrapped", [eg])
    except* TypeError:
        pass
    return result
""",
        namespace,
    )
    return namespace["build"]()


def main() -> int:
    if sys.version_info < (3, 11):
        print(json.dumps({"skipped": "ExceptionGroup requires Python 3.11"}))
        return 0
    inner = ValueError("inner")
    inner.add_note("note one")
    group = _group("outer", [inner, TypeError("second")])
    group.add_note("group note")
    snapshot = capture_exception(group)
    checks = {
        "group_type": snapshot["type"] == "ExceptionGroup",
        "group_message": snapshot["message"] == "outer",
        "group_notes": snapshot.get("notes") == ["group note"],
        "group_children": len(snapshot.get("exceptions", [])) == 2,
        "child_type": snapshot["exceptions"][0]["type"] == "ValueError",
        "child_message": snapshot["exceptions"][0]["message"] == "inner",
        "child_notes": snapshot["exceptions"][0].get("notes") == ["note one"],
        "child_frames": isinstance(snapshot["exceptions"][0]["frames"], list),
    }

    nested = _group(
        "top",
        [
            _group("mid", [KeyError("key")]),
            RuntimeError("tail"),
        ],
    )
    nested_snapshot = capture_exception(nested)
    checks["nested"] = (
        nested_snapshot["exceptions"][0]["type"] == "ExceptionGroup"
        and nested_snapshot["exceptions"][0]["exceptions"][0]["type"] == "KeyError"
    )

    base_group = _base_group(
        "base",
        [KeyboardInterrupt(), ValueError("ordinary")],
    )
    base_snapshot = capture_exception(base_group)
    checks["base_group"] = (
        base_snapshot["type"] == "BaseExceptionGroup"
        and len(base_snapshot.get("exceptions", [])) == 2
    )

    starred = _except_star_group()
    if starred is None:
        checks["except_star"] = True
    else:
        starred_snapshot = capture_exception(starred)
        checks["except_star"] = (
            starred_snapshot["message"] == "wrapped"
            and starred_snapshot["exceptions"][0]["type"] == "ExceptionGroup"
            and starred_snapshot["exceptions"][0]["exceptions"][0]["type"]
            == "ValueError"
        )

    try:
        try:
            raise ZeroDivisionError("cause")
        except ZeroDivisionError as exc:
            raise ValueError("effect") from exc
    except ValueError as exc:
        chain = capture_exception(exc)
    checks["cause_chain"] = (
        chain.get("relation") == "cause"
        and chain.get("chained", {}).get("type") == "ZeroDivisionError"
    )

    many_notes = ValueError("notes")
    for index in range(20):
        many_notes.add_note(f"note {index}")
    notes_snapshot = capture_exception(many_notes)
    checks["notes_bound"] = (
        len(notes_snapshot.get("notes", [])) == 16
        and notes_snapshot.get("notes_truncated") is True
    )

    wide = _group(
        "wide",
        [ValueError(str(index)) for index in range(30)],
    )
    wide_snapshot = capture_exception(wide)
    checks["children_bound"] = (
        len(wide_snapshot.get("exceptions", [])) == 10
        and wide_snapshot.get("exceptions_truncated") is True
    )

    deep: BaseException = ValueError("deep")
    for index in range(12):
        deep = _group(f"level {index}", [deep])
    deep_snapshot = capture_exception(deep)
    checks["depth_bound"] = _depth(deep_snapshot) <= 9 and _has_flag(
        deep_snapshot, "chain_truncated"
    )

    cycle_snapshot = capture_exception(_cyclic_group())
    checks["cycle"] = _has_flag(cycle_snapshot, "cycle")

    mixed = capture_exception(
        _base_group("mixed", [KeyboardInterrupt(), ValueError("kept")])
    )
    pruned = ErrorFilter().prune_groups(mixed)
    checks["prune_control_flow"] = (
        pruned is not None
        and len(pruned.get("exceptions", [])) == 1
        and pruned["exceptions"][0]["type"] == "ValueError"
    )
    only_control = capture_exception(
        _base_group("only", [KeyboardInterrupt()])
    )
    checks["prune_all_children"] = ErrorFilter().prune_groups(only_control) is None
    ignored = capture_exception(_group("ignored", [ValueError("drop me")]))
    checks["prune_ignored"] = (
        ErrorFilter(("type:ValueError",)).prune_groups(ignored) is None
    )
    nested_control = capture_exception(
        _base_group(
            "outer",
            [_base_group("inner", [KeyboardInterrupt(), ValueError("kept")])],
        )
    )
    nested_pruned = ErrorFilter().prune_groups(nested_control)
    checks["prune_nested"] = (
        nested_pruned is not None
        and nested_pruned["exceptions"][0]["exceptions"][0]["type"] == "ValueError"
    )

    hostile_note = ValueError("hostile")
    hostile_note.__notes__ = [object()]
    hostile_snapshot = capture_exception(hostile_note)
    checks["non_string_note_skipped"] = "notes" not in hostile_snapshot

    canary = "ghp_" + "a" * 36
    secret_note = ValueError("secret")
    secret_note.add_note(f"credential {canary}")
    redacted = strelton.redact(capture_exception(secret_note))
    checks["notes_redacted"] = canary not in json.dumps(redacted)

    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _depth(snapshot: dict[str, Any]) -> int:
    if "exceptions" not in snapshot:
        return 0
    return 1 + max((_depth(child) for child in snapshot["exceptions"]), default=0)


def _has_flag(snapshot: dict[str, Any], flag: str) -> bool:
    if snapshot.get(flag) is True:
        return True
    return any(
        _has_flag(child, flag) for child in snapshot.get("exceptions", [])
    )


if __name__ == "__main__":
    raise SystemExit(main())
