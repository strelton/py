from __future__ import annotations

import json
import multiprocessing as mp
import platform
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "packages"))

import strelton  # noqa: E402

DSN = f"http://bra_test_{'a' * 24}@127.0.0.1:9/os-spawn"


def _child(path: str) -> None:
    seen: list[dict] = []
    strelton.init(dsn=DSN, dry_run=True, mode="inline", handler=seen.append)
    try:
        raise ValueError("os spawn")
    except ValueError as exc:
        strelton.capture_exception(exc)
    Path(path).write_text(
        json.dumps({"events": len(seen)}), encoding="utf-8"
    )


def _run(method: str, directory: Path) -> bool:
    path = directory / f"result-{method}.json"
    context = mp.get_context(method)
    process = context.Process(target=_child, args=(str(path),))
    process.start()
    process.join(60)
    if process.exitcode != 0 or not path.exists():
        return False
    return json.loads(path.read_text(encoding="utf-8")).get("events") == 1


def main() -> int:
    methods = ["spawn"]
    if "forkserver" in mp.get_all_start_methods():
        methods.append("forkserver")
    results: dict[str, bool] = {}
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        for method in methods:
            results[method] = _run(method, root)
    payload = {
        "passed": all(results.values()),
        "platform": platform.system(),
        "release": platform.release(),
        "python": platform.python_version(),
        "methods": results,
    }
    print(json.dumps(payload, sort_keys=True))
    return 0 if payload["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
