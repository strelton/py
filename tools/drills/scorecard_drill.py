import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def main() -> int:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        json_path = root / "scorecard.json"
        markdown_path = root / "SCORECARD.md"
        completed = subprocess.run(
            [
                sys.executable,
                str(REPO / "tools" / "scorecard.py"),
                "--json",
                str(json_path),
                "--markdown",
                str(markdown_path),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        try:
            result = json.loads(json_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            result = {}
    baseline = result.get("sentry_baseline") or {}
    comparison = baseline.get("comparison") or {}
    executed = result.get("executed") or {}
    checks = {
        "exit": completed.returncode == 0,
        "baseline": baseline.get("available") is True,
        "metrics": set(comparison) == {"import", "rss_delta", "init", "capture_1000"},
        "counts": executed.get("registered_drills", 0) > 0
        and executed.get("done_plan_items", 0) > 0,
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
