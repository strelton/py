import json

from strelton.consent import ConsentState, default_for_region
from strelton.process import next_sequence, process_identity
from strelton.redaction import redact, redact_with_stats


def main() -> int:
    checks: dict[str, bool] = {}
    cleaned = redact(
        {
            "password": "secret",
            "card": "4111 1111 1111 1111",
            "ip": "203.0.113.7",
            "nested": {"token": "abc"},
        }
    )
    checks["redaction"] = (
        cleaned["password"] == "[Filtered]"
        and cleaned["card"] == "[Filtered]"
        and cleaned["ip"] == "203.0.113.0"
        and cleaned["nested"]["token"] == "[Filtered]"
    )
    value, stats = redact_with_stats({"password": "secret"})
    checks["stats"] = (
        value["password"] == "[Filtered]"
        and set(stats)
        == {
            "deadline",
            "entropy",
            "errors",
            "ip",
            "keys",
            "patterns",
            "truncated",
        }
    )

    consent = ConsentState({"errors"})
    checks["consent"] = (
        consent.allows("errors")
        and not consent.allows("analytics")
        and default_for_region("eu") == frozenset({"errors"})
        and default_for_region("us") != frozenset({"errors"})
    )
    consent.withdraw("errors")
    checks["withdraw"] = not consent.allows("errors")

    identity = process_identity()
    first = next_sequence()
    second = next_sequence()
    checks["process"] = (
        identity.pid > 0
        and identity.ppid >= 0
        and bool(identity.process_id)
        and bool(identity.boot_id)
        and bool(identity.model)
        and second == first + 1
        and process_identity() == identity
    )
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
