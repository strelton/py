import json
from pathlib import Path

from strelton.dedupe import event_fingerprint
from strelton.observability.tracing import _sample, configure_tracing
from strelton.redaction import redact

VECTORS = Path(__file__).resolve().parents[2] / "vectors" / "conformance.json"


def main() -> int:
    pack = json.loads(VECTORS.read_text(encoding="utf-8"))
    checks: dict[str, bool] = {
        "version": pack.get("version") == 1,
        "source": bool(pack.get("source")),
    }
    for case in pack["redaction"]:
        checks[f"redaction_{case['name']}"] = (
            redact(case["input"]) == case["expected"]
        )
    for case in pack["fingerprint"]:
        checks[f"fingerprint_{case['name']}"] = (
            event_fingerprint(case["event"]) == case["expected"]
        )
    for case in pack["grouping"]:
        checks[f"grouping_{case['name']}"] = (
            event_fingerprint(case["event"]) == case["expected"]
        )
    for case in pack["sampling"]:
        configure_tracing(True, float(case["rate"]))
        checks[f"sampling_{case['name']}"] = (
            _sample(case["trace_id"]) is case["expected"]
        )
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
