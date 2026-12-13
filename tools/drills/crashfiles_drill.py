import json
import os
import stat
import tempfile
import time
from pathlib import Path

from ingest.simulator import IngestServer

import strelton
from strelton.crashfiles import (
    cancel_watchdog,
    classify_exit,
    deliver_crash_files,
    dump_watchdog,
    install_faulthandler,
    parse_faulthandler,
    read_crash_files,
    signal_name,
    uninstall_faulthandler,
)

KEY = "bra_test_" + "c" * 24
CRASH_TEXT = """Fatal Python error: Segmentation fault

Current thread 0x00007f0000000001 (most recent call first):
  File "/app/main.py", line 10 in <module>
  File "/app/lib.py", line 20 in work

Thread 0x00007f0000000002:
  File "/app/worker.py", line 5 in run
"""


def main() -> int:
    server = IngestServer().start()
    dsn = f"http://{KEY}@127.0.0.1:{server.port}/demo"
    checks: dict[str, bool] = {}
    previous_crash_dir = os.environ.get("STRELTON_CRASH_DIR")
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        crash_dir = root / "crashes"
        crash_dir.mkdir(mode=0o700)
        pending = crash_dir / "faulthandler-999-1.txt"
        pending.write_text(CRASH_TEXT, encoding="utf-8")
        os.chmod(pending, 0o600)
        os.environ["STRELTON_CRASH_DIR"] = str(crash_dir)
        try:
            checks["init"] = strelton.init(dsn=dsn, mode="inline")
            strelton.flush(2.0)
            delivered = _last(server, "crash")
            checks["auto_deliver"] = (
                delivered.get("source") == "faulthandler"
                and delivered.get("fatal") == "Segmentation fault"
                and not pending.exists()
            )

            parsed = parse_faulthandler(CRASH_TEXT)
            checks["parse"] = (
                parsed["fatal"] == "Segmentation fault"
                and len(parsed["threads"]) == 2
                and len(parsed["threads"][0]["frames"]) == 2
                and parsed["threads"][0]["frames"][0]["function"] == "<module>"
            )

            path = install_faulthandler(crash_dir)
            checks["install"] = (
                path.is_file()
                and stat.S_IMODE(path.stat().st_mode) == 0o600
                and stat.S_IMODE(crash_dir.stat().st_mode) == 0o700
                and install_faulthandler(crash_dir) == path
            )
            uninstall_faulthandler()

            pending = crash_dir / "faulthandler-999-2.txt"
            pending.write_text(CRASH_TEXT, encoding="utf-8")
            os.chmod(pending, 0o600)
            checks["manual_deliver"] = (
                deliver_crash_files(crash_dir) == 1
                and not pending.exists()
            )
            strelton.flush(2.0)
            manual = _last(server, "crash")
            checks["manual_event"] = (
                manual.get("event_type") == "crash"
                and manual.get("threads") == parsed["threads"]
            )

            watchdog_dir = root / "watchdog"
            watchdog = dump_watchdog(0.05, watchdog_dir)
            time.sleep(0.2)
            cancel_watchdog()
            checks["watchdog"] = (
                watchdog.is_file()
                and watchdog.stat().st_size > 0
                and "Thread" in watchdog.read_text(
                    encoding="utf-8", errors="replace"
                )
            )
            checks["read_crash_files"] = len(
                read_crash_files(watchdog_dir)
            ) == 1

            checks["classify"] = (
                classify_exit(0).kind == "normal"
                and classify_exit(2).kind == "sys_exit"
                and classify_exit(-15).signal_number == 15
                and classify_exit(1, uncaught=ValueError()).kind
                == "uncaught_exception"
                and classify_exit(1, oom_suspected=True).kind
                == "oom_suspected"
            )
            checks["signal_name"] = signal_name(15).startswith("SIG")
        finally:
            uninstall_faulthandler()
            strelton.close()
            server.stop()
            if previous_crash_dir is None:
                os.environ.pop("STRELTON_CRASH_DIR", None)
            else:
                os.environ["STRELTON_CRASH_DIR"] = previous_crash_dir
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _last(server: IngestServer, event_type: str) -> dict[str, object]:
    for request in reversed(server.requests()):
        payload = request.get("payload", {})
        if isinstance(payload, dict) and payload.get("event_type") == event_type:
            return payload
    return {}


if __name__ == "__main__":
    raise SystemExit(main())
