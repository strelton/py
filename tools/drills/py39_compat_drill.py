import json

import compat_matrix


def main() -> int:
    row = compat_matrix.probe("3.9")
    checks = {
        "proven": row["status"] == "proven",
        "modules": row.get("modules", 0) >= 200,
        "failed": row.get("failed") == [],
    }
    print(json.dumps({"status": row["status"], **checks}, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
