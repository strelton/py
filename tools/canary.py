#!/usr/bin/env python3

from __future__ import annotations

import json
import sys

from canary_sdks import build_canaries, digest_canaries, validate_canary

import strelton


def main() -> int:
    canaries = build_canaries()
    assert len(canaries) == 8, canaries
    failures = {
        name: validate_canary(event)
        for name, event in canaries.items()
        if validate_canary(event)
    }
    assert not failures, failures
    events: list[dict] = []
    strelton.init(
        dsn="https://bra_test_" + "f" * 24 + "@localhost/1",
        dry_run=True,
        handler=events.append,
        environment="canary",
        release="canary",
    )
    strelton.capture_message("canary", level="info")
    strelton.flush(1.0)
    strelton.close(1.0)
    assert len(events) == 1, events
    event = events[0]
    required = {"event_id", "timestamp", "platform", "sdk", "environment", "release"}
    missing = required - set(event)
    assert not missing, missing
    print(
        json.dumps(
            {
                "ok": True,
                "canaries": len(canaries),
                "digest": digest_canaries(canaries),
                "python": sys.version.split()[0],
                "event_id": event["event_id"],
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
