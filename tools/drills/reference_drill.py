import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def main() -> int:
    completed = subprocess.run(
        [
            sys.executable,
            str(REPO / "tools" / "gen_reference.py"),
            "--check",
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
        "config": result.get("CONFIG.md") is True,
        "api": result.get("API.md") is True,
        "integrations": result.get("INTEGRATIONS.md") is True,
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
