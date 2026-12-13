import json
import sys

from strelton.print_capture import capture_print


def main() -> int:
    events: list[dict] = []
    with capture_print(enabled=True, echo=False, handler=events.append) as capture:
        print("hello stdout")
        print("password=super-secret", file=sys.stderr)
    checks = {
        "stdout": any(
            event["source"] == "stdout" and event["message"] == "hello stdout"
            for event in events
        ),
        "stderr": any(event["source"] == "stderr" for event in events),
        "redacted": "super-secret" not in json.dumps(events),
        "snapshot": capture.snapshot()["lines"]["stdout"] == ["hello stdout"],
    }
    with capture_print(enabled=False, handler=events.append) as disabled:
        pass
    checks["disabled"] = disabled.snapshot()["lines"] == {"stdout": [], "stderr": []}
    with capture_print(
        enabled=True, echo=False, max_lines=1, handler=events.append
    ) as bounded:
        print("first")
        print("second")
    checks["bounded"] = bounded.snapshot()["dropped"] == 1
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
