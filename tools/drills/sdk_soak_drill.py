import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def main() -> int:
    completed = subprocess.run(
        [
            sys.executable,
            str(REPO / "tools" / "soak.py"),
            "--seconds",
            "0.5",
            "--interval",
            "0.01",
            "--max-growth-mb",
            "8",
            "--max-threads",
            "8",
            "--json",
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    try:
        result = json.loads(completed.stdout)
    except ValueError:
        result = {}
    checks = {
        "exit": completed.returncode == 0,
        "passed": result.get("passed") is True,
        "initialized": result.get("initialized") is True,
        "events": isinstance(result.get("events"), int) and result["events"] > 0,
        "growth": isinstance(result.get("growth_mb"), (int, float))
        and result["growth_mb"] <= 8,
        "threads": isinstance(result.get("peak_threads"), int)
        and result["peak_threads"] <= 8,
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
