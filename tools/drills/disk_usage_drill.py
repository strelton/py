import json
import tempfile
from pathlib import Path

from strelton.disk_usage import path_usage, usage_many


def main() -> int:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "a.txt").write_bytes(b"12345")
        (root / "nested").mkdir()
        (root / "nested" / "b.txt").write_bytes(b"123")
        (root / "link").symlink_to(root / "a.txt")
        usage = path_usage(root)
        checks = {
            "files": usage["files"] == 2,
            "directories": usage["directories"] == 1,
            "bytes": usage["bytes"] == 8,
            "symlink": usage["symlinks"] == 1,
            "disk": usage["device_bytes"] > 0 and 0 <= usage["percent_used"] <= 100,
            "no_content": "12345" not in json.dumps(usage),
        }
        bounded = path_usage(root, max_entries=1)
        checks["bounded"] = bounded["truncated"] is True
        checks["missing"] = path_usage(root / "missing")["exists"] is False
        checks["many"] = len(usage_many([root, root / "missing"])) == 2
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
