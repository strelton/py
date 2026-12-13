import contextlib
import io
import json
import tempfile
from pathlib import Path

from strelton import cli
from strelton.coldstart import (
    ColdStartError,
    ColdStartTracker,
    analyze_importtime,
    capture_importtime,
    cold_start_report,
)

IMPORTTIME = """import time: self [us] | cumulative | imported package
import time:       200 |        200 | _io
import time:      1500 |       1700 | json
import time:       100 |       1800 | json.decoder
"""


def main() -> int:
    checks: dict[str, bool] = {}
    tracker = ColdStartTracker(started_at=100.0)
    tracker.mark("sdk_init", at=100.1)
    tracker.mark("app_init", at=100.3)
    tracker.mark("first_event", at=100.8)
    summary = tracker.summary(at=101.0)
    checks["phases"] = (
        summary["total_ms"] == 1000.0
        and [phase["duration_ms"] for phase in summary["phases"]]
        == [100.0, 200.0, 500.0]
        and summary["first_event_ms"] == 500.0
    )
    checks["errors"] = all(
        (
            _raises(lambda: tracker.mark("unknown", at=102.0)),
            _raises(lambda: tracker.mark("sdk_init", at=99.0)),
            _raises(lambda: tracker.summary(at=99.0)),
            _raises(lambda: cold_start_report()),
        )
    )

    analysis = analyze_importtime(IMPORTTIME, limit=2)
    checks["imports"] = (
        analysis["entries"] == 3
        and analysis["total_self_ms"] == 1.8
        and len(analysis["slowest_self"]) == 2
        and analysis["slowest_self"][0]["module"] == "json"
        and analysis["slowest_cumulative"][0]["module"] == "json.decoder"
    )
    captured = capture_importtime("colorsys", limit=50)
    checks["capture"] = (
        captured["entries"] > 0
        and any(
            entry["module"].startswith("colorsys")
            for entry in captured["slowest_cumulative"]
        )
    )
    checks["bad_module"] = _raises(lambda: capture_importtime("os;rm -rf /"))
    checks["no_records"] = _raises(lambda: analyze_importtime("nothing here"))
    checks["bad_input"] = _raises(lambda: analyze_importtime(1))

    over = cold_start_report(tracker, budget_ms=900.0, at=101.0)
    under = cold_start_report(tracker, budget_ms=1100.0, at=101.0)
    checks["budget"] = over["ok"] is False and under["ok"] is True
    imported = cold_start_report(importtime_text=IMPORTTIME, budget_ms=2.0)
    checks["import_report"] = (
        imported["ok"] is True
        and imported["total_ms"] == 1.8
        and imported["phases"] == []
    )

    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "importtime.txt"
        path.write_text(IMPORTTIME, encoding="utf-8")
        payload = _cli(
            ["--json", "coldstart", "--importtime", str(path), "--limit", "1"]
        )
        checks["cli"] = (
            payload["ok"] is True
            and payload["entries"] == 3
            and len(payload["slowest_self"]) == 1
        )
        captured_payload = _cli(
            ["--json", "coldstart", "--capture-module", "colorsys", "--limit", "1"]
        )
        checks["cli_capture"] = (
            captured_payload["ok"] is True
            and captured_payload["entries"] > 0
        )

    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _cli(argv) -> dict:
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        code = cli.main(argv)
    if code != 0:
        raise RuntimeError(f"cli failed with {code}")
    return json.loads(output.getvalue())


def _raises(function) -> bool:
    try:
        function()
    except ColdStartError:
        return True
    return False


if __name__ == "__main__":
    raise SystemExit(main())
