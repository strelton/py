import contextlib
import io
import json
import sys
import tempfile
import types
from pathlib import Path

from strelton import cli
from strelton.explain import explain_event, explain_text
from strelton.inventory import ImportSnapshot, ImportTimer, import_inventory


def main() -> int:
    checks: dict[str, bool] = {}
    event = {
        "event_id": "evt_1",
        "event_type": "exception",
        "type": "exception",
        "message": "boom",
        "sdk": {"name": "strelton"},
        "scope": {"user": {"id": "[Filtered]"}},
        "context": {"password": "[Filtered]", "long": "__truncated__"},
        "frames": [{"module": "app", "function": "view", "in_app": True}],
        "sampled": False,
        "dedupe": {"fingerprint": "abc123", "suppressed": 2},
    }
    explanation = explain_event(event, sample_rate=0.25)
    checks["explain"] = (
        explanation["event_id"] == "evt_1"
        and explanation["built"]["scope_keys"] == ["user"]
        and explanation["redaction"]["filtered"] == 2
        and explanation["redaction"]["truncated"] == 1
        and "scope.user.id" in explanation["redaction"]["filtered_fields"]
        and explanation["sampling"]["sampled"] is False
        and explanation["grouping"]["fingerprint"] == "abc123"
        and explanation["grouping"]["suppressed"] == 2
    )
    text = explain_text(explanation)
    checks["text"] = "evt_1" in text and "Redaction" in text and "abc123" in text

    with ImportTimer() as timer:
        __import__("colorsys")

    inventory = import_inventory(timer)
    checks["inventory"] = (
        isinstance(inventory["slow_imports"], list)
        and any(
            item["module"] == "colorsys" for item in inventory["slow_imports"]
        )
        and isinstance(inventory["loaded_distributions"], list)
        and inventory["metadata_available"] is True
        and inventory["module_count"] > 0
    )

    snapshot = ImportSnapshot()
    sys.modules["strelton_snapshot_probe"] = types.ModuleType(
        "strelton_snapshot_probe"
    )
    checks["snapshot"] = (
        "strelton_snapshot_probe" in snapshot.new_modules()
        and "new_modules" in snapshot.report()
    )
    del sys.modules["strelton_snapshot_probe"]

    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "event.json"
        path.write_text(json.dumps(event), encoding="utf-8")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = cli.main(["--json", "explain", "--file", str(path)])
        payload = json.loads(output.getvalue())
        checks["cli_explain"] = (
            code == 0
            and payload["ok"] is True
            and payload["explanation"]["event_id"] == "evt_1"
            and "Redaction" in payload["text"]
        )
        inventory_output = io.StringIO()
        with contextlib.redirect_stdout(inventory_output):
            inventory_code = cli.main(["--json", "deps", "inventory"])
        inventory_payload = json.loads(inventory_output.getvalue())
        checks["cli_inventory"] = (
            inventory_code == 0
            and inventory_payload["ok"] is True
            and "loaded_distributions" in inventory_payload["inventory"]
        )

    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
