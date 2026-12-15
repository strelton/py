from __future__ import annotations

import json
import multiprocessing as mp
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "packages"))

DSN = f"http://bra_test_{'a' * 24}@127.0.0.1:9/gpu-soft"


def _capture(exc: BaseException, seen: list[dict]) -> None:
    import strelton

    try:
        raise exc
    except BaseException as raised:
        strelton.capture_exception(raised)


def _worker(path: str) -> None:
    import torch

    import strelton

    seen: list[dict] = []
    strelton.init(dsn=DSN, dry_run=True, mode="inline", handler=seen.append)
    _capture(torch.cuda.OutOfMemoryError("CUDA out of memory"), seen)
    _capture(torch.distributed.DistBackendError("NCCL timeout"), seen)
    Path(path).write_text(
        json.dumps(
            {
                "events": len(seen),
                "types": [event.get("type", "") for event in seen],
            }
        ),
        encoding="utf-8",
    )


def main() -> int:
    try:
        import torch
    except ImportError:
        print(json.dumps({"passed": True, "skipped": "torch unavailable"}))
        return 0

    import strelton

    seen: list[dict] = []
    strelton.init(dsn=DSN, dry_run=True, mode="inline", handler=seen.append)
    _capture(torch.cuda.OutOfMemoryError("CUDA out of memory"), seen)
    _capture(torch.distributed.DistBackendError("NCCL timeout"), seen)
    local = {
        "events": len(seen),
        "types": [event.get("type", "") for event in seen],
    }
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "worker.json"
        context = mp.get_context("spawn")
        process = context.Process(target=_worker, args=(str(path),))
        process.start()
        process.join(60)
        worker = (
            json.loads(path.read_text(encoding="utf-8"))
            if process.exitcode == 0 and path.exists()
            else {"events": 0, "types": []}
        )
    payload = {
        "passed": (
            local["events"] == 2
            and any("OutOfMemory" in name for name in local["types"])
            and any("Backend" in name for name in local["types"])
            and worker["events"] == 2
        ),
        "torch": torch.__version__,
        "device": "cuda" if torch.cuda.is_available() else "cpu",
        "local": local,
        "worker": worker,
    }
    print(json.dumps(payload, sort_keys=True))
    return 0 if payload["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
