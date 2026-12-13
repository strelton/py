import asyncio
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable

from ingest.simulator import IngestServer

import strelton
from strelton.jobs import CheckInError

KEY = "bra_test_" + "j" * 24
REPO = Path(__file__).resolve().parents[2]


def main() -> int:
    server = IngestServer().start()
    dsn = f"http://{KEY}@127.0.0.1:{server.port}/demo"
    checks: dict[str, bool] = {}
    try:
        initialized = strelton.init(dsn=dsn, mode="inline")
        checks["init"] = initialized
        checks["status_lazy"] = strelton.CheckInStatus.OK.value == "ok"

        strelton.capture_check_in(
            "etl",
            "in_progress",
            schedule="0 * * * *",
            environment="staging",
        )
        strelton.flush(2.0)
        started = _last(server)
        checks["in_progress"] = (
            started.get("event_type") == "job"
            and started.get("type") == "check_in"
            and started.get("check_in_id") == "etl"
            and started.get("status") == "in_progress"
            and started.get("schedule") == "0 * * * *"
            and started.get("check_in_environment") == "staging"
        )

        with strelton.monitor("context", schedule="daily"):
            pass
        strelton.flush(2.0)
        context = _last(server)
        checks["context"] = (
            context.get("check_in_id") == "context"
            and context.get("status") == "ok"
            and isinstance(context.get("duration"), (int, float))
            and context.get("duration") >= 0
        )

        @strelton.monitor("decorated", schedule="weekly")
        def decorated(value: int) -> int:
            return value + 1

        checks["decorated_value"] = decorated(41) == 42
        strelton.flush(2.0)
        checks["decorated"] = _last(server).get("status") == "ok"

        @strelton.monitor("async-job")
        async def async_job() -> int:
            return 7

        checks["async_value"] = asyncio.run(async_job()) == 7
        strelton.flush(2.0)
        checks["async"] = _last(server).get("status") == "ok"

        try:
            with strelton.monitor("fails"):
                raise ValueError("job boom")
        except ValueError:
            pass
        strelton.flush(2.0)
        failed = _last(server)
        checks["error"] = (
            failed.get("status") == "error"
            and failed.get("error", {}).get("type") == "ValueError"
            and "job boom" in failed.get("error", {}).get("message", "")
        )

        strelton.capture_check_in(
            "manual",
            "error",
            duration=1.25,
            error=RuntimeError("manual boom"),
        )
        strelton.flush(2.0)
        manual = _last(server)
        checks["manual_error"] = (
            manual.get("status") == "error"
            and manual.get("duration") == 1.25
            and manual.get("error", {}).get("type") == "RuntimeError"
        )

        checks["bad_status"] = _raises(
            CheckInError,
            lambda: strelton.capture_check_in("bad", "unknown"),
        )
        checks["bad_name"] = _raises(
            CheckInError,
            lambda: strelton.capture_check_in("", "ok"),
        )
        checks["bad_monitor"] = _raises(
            CheckInError,
            lambda: strelton.monitor(""),
        )
        strelton.close()

        checks.update(_cli_checks(server, dsn))
    finally:
        strelton.close()
        server.stop()
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _cli_checks(server: IngestServer, dsn: str) -> dict[str, bool]:
    checks: dict[str, bool] = {}
    with tempfile.TemporaryDirectory() as directory:
        base = Path(directory)
        good = base / "good_job.py"
        good.write_text(
            "import sys\n"
            "print('args=' + ','.join(sys.argv[1:]), file=sys.stderr)\n",
            encoding="utf-8",
        )
        bad = base / "bad_job.py"
        bad.write_text("raise RuntimeError('cli boom')\n", encoding="utf-8")
        module = base / "mod_job.py"
        module.write_text(
            "import sys\nprint('module ran', file=sys.stderr)\n",
            encoding="utf-8",
        )
        alias = base / "alias_job.py"
        alias.write_text("pass\n", encoding="utf-8")
        exits = base / "exit_job.py"
        exits.write_text("raise SystemExit(7)\n", encoding="utf-8")
        env = dict(os.environ)
        env["PYTHONPATH"] = os.pathsep.join(
            (
                str(base),
                str(REPO / "packages"),
                str(REPO / "tools"),
            )
        )
        env["STRELTON_DSN"] = dsn
        env.pop("STRELTON_DRY_RUN", None)
        env.pop("STRELTON_ENABLED", None)
        command = [
            sys.executable,
            "-m",
            "strelton.cli",
            "--json",
            "run",
            str(good),
            "alpha",
            "--flag",
        ]
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=20,
            env=env,
        )
        checks["cli_exit"] = completed.returncode == 0
        checks["cli_args"] = "args=alpha,--flag" in completed.stderr
        try:
            payload = json.loads(completed.stdout)
        except ValueError:
            payload = {}
        checks["cli_json"] = payload.get("exit_code") == 0
        checks["cli_check_in"] = _has_check_in(
            server, good.stem, "ok"
        )

        module_run = subprocess.run(
            [
                sys.executable,
                "-m",
                "strelton.cli",
                "--json",
                "run",
                "-m",
                module.stem,
            ],
            capture_output=True,
            text=True,
            timeout=20,
            env=env,
        )
        checks["cli_module_exit"] = module_run.returncode == 0
        checks["cli_module"] = _has_check_in(
            server, module.stem, "ok"
        )

        alias_run = subprocess.run(
            [sys.executable, "-m", "strelton.run", str(alias)],
            capture_output=True,
            text=True,
            timeout=20,
            env=env,
        )
        checks["cli_run_module"] = (
            alias_run.returncode == 0
            and _has_check_in(server, alias.stem, "ok")
        )

        exit_run = subprocess.run(
            [sys.executable, "-m", "strelton.run", str(exits)],
            capture_output=True,
            text=True,
            timeout=20,
            env=env,
        )
        checks["run_exit_code"] = exit_run.returncode == 7
        checks["run_quiet"] = exit_run.stdout == ""

        failed = subprocess.run(
            [*command[:5], str(bad)],
            capture_output=True,
            text=True,
            timeout=20,
            env=env,
        )
        checks["cli_error_exit"] = failed.returncode == 1
        checks["cli_error_check_in"] = _has_check_in(
            server, bad.stem, "error"
        )
        checks["cli_crash_event"] = any(
            request["payload"].get("type") == "RuntimeError"
            for request in server.requests()
        )
    return checks


def _last(server: IngestServer) -> dict[str, object]:
    requests = server.requests()
    if not requests:
        return {}
    payload = requests[-1].get("payload", {})
    return payload if isinstance(payload, dict) else {}


def _has_check_in(
    server: IngestServer,
    name: str,
    status: str,
) -> bool:
    for request in server.requests():
        payload = request.get("payload", {})
        if (
            isinstance(payload, dict)
            and payload.get("check_in_id") == name
            and payload.get("status") == status
        ):
            return True
    return False


def _raises(exc_type: type[BaseException], func: Callable[[], object]) -> bool:
    try:
        func()
    except exc_type:
        return True
    return False


if __name__ == "__main__":
    raise SystemExit(main())
