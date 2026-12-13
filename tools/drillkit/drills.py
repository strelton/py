import json
import time

from .evidence import DrillResult
from .ingest import send_event
from .sandbox import ROOT, base_env, interpreter_argv, run_command

CORE_VERSION = "0.0.1"


def hello() -> DrillResult:
    code = "import strelton; print(strelton.__version__)"
    result = run_command(interpreter_argv("3.13", code), env=base_env())
    exit_ok = result.returncode == 0
    version_ok = result.stdout.strip() == CORE_VERSION
    return DrillResult(
        "hello",
        exit_ok and version_ok,
        result.duration_ms,
        {"exit_zero": exit_ok, "version_ok": version_ok},
        result.stderr.strip(),
        {"argv": " ".join(result.argv)},
    )


def ingest_roundtrip() -> DrillResult:
    from ingest.simulator import IngestServer

    start = time.perf_counter()
    server = IngestServer().start()
    try:
        status, body = send_event(server.base_url, {"message": "hello", "value": 42})
        received = server.requests()
        accepted = status == 202
        recorded = len(received) == 1 and received[0]["payload"].get("message") == "hello"
        sequenced = bool(received) and received[0]["sequence"] == 1
        return DrillResult(
            "ingest-roundtrip",
            accepted and recorded and sequenced,
            (time.perf_counter() - start) * 1000.0,
            {"accepted": accepted, "recorded": recorded, "sequenced": sequenced},
            body,
            {"base_url": server.base_url},
        )
    finally:
        server.stop()


def ingest_fault_500() -> DrillResult:
    from ingest.simulator import IngestServer

    start = time.perf_counter()
    server = IngestServer(fault="status500").start()
    try:
        status, body = send_event(server.base_url, {"message": "fault"})
        received = server.requests()
        returned_500 = status == 500
        recorded = len(received) == 1
        return DrillResult(
            "ingest-fault-500",
            returned_500 and recorded,
            (time.perf_counter() - start) * 1000.0,
            {"returned_500": returned_500, "recorded": recorded},
            body,
            {"base_url": server.base_url},
        )
    finally:
        server.stop()


def safe_values() -> DrillResult:
    script = ROOT / "tools" / "drills" / "safe_values_drill.py"
    argv = ["uv", "run", "--no-project", "--python", "3.13", "python", str(script)]
    result = run_command(argv, env=base_env())
    try:
        checks = json.loads(result.stdout.strip() or "{}")
    except json.JSONDecodeError:
        checks = {"json_parse": False}
    invariants = {key: bool(value) for key, value in checks.items()}
    passed = result.returncode == 0 and bool(invariants) and all(invariants.values())
    return DrillResult(
        "safe-values",
        passed,
        result.duration_ms,
        invariants,
        result.stderr.strip(),
        {"argv": " ".join(result.argv)},
    )


def stack_capture() -> DrillResult:
    script = ROOT / "tools" / "drills" / "stack_drill.py"
    argv = ["uv", "run", "--no-project", "--python", "3.13", "python", str(script)]
    result = run_command(argv, env=base_env())
    try:
        checks = json.loads(result.stdout.strip() or "{}")
    except json.JSONDecodeError:
        checks = {"json_parse": False}
    invariants = {key: bool(value) for key, value in checks.items()}
    passed = result.returncode == 0 and bool(invariants) and all(invariants.values())
    return DrillResult(
        "stack-capture",
        passed,
        result.duration_ms,
        invariants,
        result.stderr.strip(),
        {"argv": " ".join(result.argv)},
    )


def exception_hooks() -> DrillResult:
    script = ROOT / "tools" / "drills" / "hooks_drill.py"
    argv = ["uv", "run", "--no-project", "--python", "3.13", "python", str(script)]
    result = run_command(argv, env=base_env())
    try:
        checks = json.loads(result.stdout.strip() or "{}")
    except json.JSONDecodeError:
        checks = {"json_parse": False}
    invariants = {key: bool(value) for key, value in checks.items()}
    passed = result.returncode == 0 and bool(invariants) and all(invariants.values())
    return DrillResult(
        "exception-hooks",
        passed,
        result.duration_ms,
        invariants,
        result.stderr.strip(),
        {"argv": " ".join(result.argv)},
    )
