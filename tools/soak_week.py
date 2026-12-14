from __future__ import annotations

import argparse
import contextlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SOAK = ROOT / "tools" / "soak.py"


def _run(seconds: float, max_growth_mb: float, max_threads: int) -> dict[str, Any]:
    completed = subprocess.run(
        [
            sys.executable,
            str(SOAK),
            "--seconds",
            str(seconds),
            "--max-growth-mb",
            str(max_growth_mb),
            "--max-threads",
            str(max_threads),
            "--json",
        ],
        capture_output=True,
        text=True,
        timeout=seconds + 120,
        env={
            **os.environ,
            "PYTHONPATH": str(ROOT / "packages"),
        },
    )
    for line in reversed(completed.stdout.splitlines()):
        try:
            return json.loads(line)
        except ValueError:
            continue
    return {"passed": False, "stderr": completed.stderr, "stdout": completed.stdout}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="strelton-soak-week")
    parser.add_argument("--days", type=float, default=7.0)
    parser.add_argument("--chunk-seconds", type=float, default=3600.0)
    parser.add_argument("--smoke-seconds", type=float, default=0.0)
    parser.add_argument("--max-growth-mb", type=float, default=8.0)
    parser.add_argument("--max-threads", type=int, default=8)
    parser.add_argument(
        "--checkpoint",
        type=Path,
        default=ROOT / "docs" / "workbook" / "EVIDENCE" / "soak" / "weekly.json",
    )
    args = parser.parse_args(argv)
    target = args.smoke_seconds or args.days * 86400
    checkpoint: dict[str, Any] = {
        "target_seconds": target,
        "completed_seconds": 0.0,
        "events": 0,
        "max_growth_mb": 0.0,
        "max_peak_threads": 0,
        "chunks": [],
        "passed": False,
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    if args.checkpoint.exists():
        with contextlib.suppress(ValueError):
            checkpoint.update(
                json.loads(args.checkpoint.read_text(encoding="utf-8"))
            )
    remaining = target - float(checkpoint.get("completed_seconds", 0.0))
    while remaining > 0:
        chunk = min(args.chunk_seconds, remaining)
        result = _run(chunk, args.max_growth_mb, args.max_threads)
        checkpoint["chunks"].append(result)
        checkpoint["max_growth_mb"] = max(
            float(checkpoint.get("max_growth_mb", 0.0)),
            float(result.get("growth_mb", 0.0)),
        )
        checkpoint["max_peak_threads"] = max(
            int(checkpoint.get("max_peak_threads", 0)),
            int(result.get("peak_threads", 0)),
        )
        if not result.get("passed"):
            checkpoint["passed"] = False
            checkpoint["last_failure"] = result
            checkpoint["updated_at"] = time.strftime(
                "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
            )
            args.checkpoint.parent.mkdir(parents=True, exist_ok=True)
            args.checkpoint.write_text(
                json.dumps(checkpoint, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            break
        checkpoint["last_failure"] = None
        checkpoint["completed_seconds"] = float(
            checkpoint.get("completed_seconds", 0.0)
        ) + chunk
        checkpoint["events"] = int(checkpoint.get("events", 0)) + int(
            result.get("events", 0)
        )
        checkpoint["passed"] = (
            float(checkpoint["completed_seconds"]) >= target
        )
        checkpoint["updated_at"] = time.strftime(
            "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
        )
        args.checkpoint.parent.mkdir(parents=True, exist_ok=True)
        args.checkpoint.write_text(
            json.dumps(checkpoint, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        remaining = target - float(checkpoint["completed_seconds"])
    print(json.dumps(checkpoint, sort_keys=True))
    return 0 if checkpoint["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
