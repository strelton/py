from __future__ import annotations

import contextlib
import random
import string
from collections.abc import Mapping
from typing import Any

import strelton
from strelton.core.connection import parse_connection
from strelton.core.safe_value import sanitize

_ALPHABET = string.printable + "\x00\xff"
_DSN = "https://bra_fuzz_test_" + "f" * 24 + "@localhost/1"


class RaisingStr(str):
    def __hash__(self) -> int:
        raise RuntimeError("unhashable")

    def __eq__(self, other: object) -> bool:
        raise RuntimeError("incomparable")

    def __str__(self) -> str:
        raise RuntimeError("unprintable")

    def __bool__(self) -> bool:
        raise RuntimeError("untruthy")


class RaisingMapping(Mapping[str, Any]):
    def __getitem__(self, key: str) -> Any:
        raise RuntimeError("unreadable")

    def __iter__(self):
        raise RuntimeError("uniterable")

    def __len__(self) -> int:
        raise RuntimeError("unsized")

    def items(self):
        return [(RaisingStr("key"), 1)]


class Unusable:
    def __bool__(self) -> bool:
        raise RuntimeError("untruthy")

    def __str__(self) -> str:
        raise RuntimeError("unprintable")

    def __hash__(self) -> int:
        raise RuntimeError("unhashable")

    def __iter__(self):
        raise RuntimeError("uniterable")

    def __len__(self) -> int:
        raise RuntimeError("unsized")


def test_random_dsn_strings_never_crash_unexpectedly():
    rng = random.Random(20261213)
    for _ in range(2000):
        candidate = "".join(rng.choice(_ALPHABET) for _ in range(rng.randrange(0, 80)))
        with contextlib.suppress(ValueError, TypeError):
            parse_connection(candidate)


def test_random_nested_values_are_sanitised():
    rng = random.Random(7)

    def value(depth: int):
        if depth <= 0:
            return rng.choice(
                [None, True, False, rng.randrange(-10**6, 10**6), "x" * rng.randrange(50)]
            )
        kind = rng.randrange(4)
        if kind == 0:
            return [value(depth - 1) for _ in range(rng.randrange(5))]
        if kind == 1:
            return {f"k{index}": value(depth - 1) for index in range(rng.randrange(5))}
        if kind == 2:
            return ("tuple", value(depth - 1))
        return value(0)

    for _ in range(500):
        sanitized = sanitize(value(3))
        assert isinstance(sanitized, (dict, list, str, int, float, bool, type(None)))


def test_hostile_mapping_keys_are_contained():
    events: list[dict[str, Any]] = []
    assert strelton.init(
        dsn=_DSN,
        dry_run=True,
        handler=events.append,
        environment="test",
        release="tests",
    )
    try:
        mapping = RaisingMapping()
        assert strelton.capture_event(
            {"event_type": "message", "tags": mapping, "message": "m"}
        )
        assert strelton.capture_log("m", attributes=mapping)
        from strelton import metrics
        from strelton.observability.logs import json_logger_adapter, structlog_processor

        assert metrics.count("n", 1, tags=mapping) is not None
        assert json_logger_adapter(mapping)
        assert structlog_processor(None, "info", mapping) is mapping
    finally:
        strelton.close(0.1)


def test_replay_rejects_non_mapping_payloads():
    events: list[dict[str, Any]] = []
    assert strelton.init(
        dsn=_DSN,
        dry_run=True,
        handler=events.append,
        environment="test",
        release="tests",
    )
    try:
        assert strelton.capture_replay(Unusable()) is None
        assert strelton.capture_replay_event(Unusable()) is False
    finally:
        strelton.close(0.1)


def test_init_with_unusable_dsn_returns_false():
    assert strelton.init(dsn=Unusable()) is False
