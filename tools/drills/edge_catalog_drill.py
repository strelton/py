import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def main() -> int:
    completed = subprocess.run(
        [sys.executable, str(REPO / "tools" / "edge_catalog.py"), "--json"],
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
        "rows": result.get("cases") == result.get("rows"),
        "mapped": result.get("covered", 0)
        + result.get("simulated", 0)
        + result.get("partial", 0)
        == result.get("cases"),
        "problems": result.get("problems") == [],
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
