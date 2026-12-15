import json
import os
import subprocess
import sys
import time
from pathlib import Path

from ingest.simulator import IngestServer

import strelton
from strelton import telemetry
from strelton._remote import KeyBundle, KeyRecord
from strelton.crashfiles import classify_exit
from strelton.dependency_audit import dependency_report
from strelton.health import cgroup_facts
from strelton.transport import Transport, TransportConfig

KEY = "bra_test_" + "c" * 24
DRILLS = Path(__file__).resolve().parent


def main() -> int:
    checks: dict[str, bool] = {}
    checks["D-CTR-011"] = _first_event()
    checks["D-CTR-012"] = _key_rotation()
    checks["D-CTR-013"] = _subprocess("remote_config")
    checks["D-CTR-018"] = _dependency_inventory()
    checks["D-CTR-014"] = _wire_negotiation()
    checks["D-CTR-015"] = _subprocess("relay")
    checks["D-CTR-016"] = _self_telemetry()
    checks["D-PRM-014"] = _cgroup_oom()
    checks["D-PRM-015"] = _subprocess("serverless")
    checks["D-PRM-016"] = _network_down()
    checks["D-PRM-017"] = _slow_ingest()
    checks["D-PRM-018"] = _subprocess("diskqueue")
    checks["D-PRM-019"] = _subprocess("hooks")
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _dependency_inventory() -> bool:
    report = dependency_report(
        distributions=[
            {"name": "django", "version": "4.2.1"},
            {"name": "mystery", "version": "1.0"},
        ],
        eol={"django": {"4.2": "2026-04-01"}},
        env={
            "STRELTON_ENVIRONMENT": "production",
            "STRELTON_DEBUG": "true",
            "STRELTON_SAMPLE_RATE": "2",
        },
        now=__import__("datetime").date(2026, 12, 13),
    )
    return (
        set(report) == {"python", "packages", "config_findings", "eol_packages", "ok"}
        and report["eol_packages"] == ["django"]
        and all(
            set(package) == {"name", "version", "eol", "status", "days_remaining"}
            for package in report["packages"]
        )
        and all(
            set(finding) == {"key", "severity", "message"}
            for finding in report["config_findings"]
        )
        and all(
            isinstance(finding["key"], str) and isinstance(finding["message"], str)
            for finding in report["config_findings"]
        )
        and all(
            "hunter2" not in str(finding)
            for finding in report["config_findings"]
        )
    )


def _first_event() -> bool:
    server = IngestServer().start()
    started = time.monotonic()
    try:
        if not strelton.init(f"http://{KEY}@127.0.0.1:{server.port}/demo", mode="inline"):
            return False
        strelton.capture_message("first event", "warning")
        strelton.flush(2.0)
        elapsed = time.monotonic() - started
        requests = server.requests()
        if not requests:
            return False
        event = requests[0]["payload"]
        return (
            elapsed < 90
            and event.get("event_type") == "message"
            and event.get("message") == "first event"
            and event.get("sdk", {}).get("name") == "strelton-python"
            and bool(event.get("event_id"))
            and isinstance(event.get("timestamp"), (int, float))
            and event.get("process", {}).get("pid") == os.getpid()
        )
    finally:
        strelton.close()
        server.stop()


def _key_rotation() -> bool:
    now = 1000.0
    bundle = KeyBundle(
        2,
        (
            KeyRecord("old", b"", status="retired"),
            KeyRecord("new", b"", status="active"),
            KeyRecord("gone", b"", status="revoked"),
        ),
    )
    overlap = KeyBundle(
        1,
        (
            KeyRecord("a", b"", not_before=0, not_after=2000),
            KeyRecord("b", b"", not_before=1500, not_after=3000),
        ),
    )
    return (
        bundle.key("old").usable(now)
        and bundle.key("new").usable(now)
        and not bundle.key("gone").usable(now)
        and [key.kid for key in bundle.active_keys(now)] == ["new"]
        and [key.kid for key in overlap.active_keys(1000)] == ["a"]
        and [key.kid for key in overlap.active_keys(1800)] == ["a", "b"]
        and [key.kid for key in overlap.active_keys(2500)] == ["b"]
    )


def _wire_negotiation() -> bool:
    server_v2 = IngestServer(wire="2").start()
    server_v1 = IngestServer(wire="1").start()
    try:
        v2 = Transport(
            TransportConfig(
                endpoint=f"{server_v2.base_url}/api/demo/envelope",
                mode="inline",
                max_retries=0,
            )
        )
        v1 = Transport(
            TransportConfig(
                endpoint=f"{server_v1.base_url}/api/demo/envelope",
                mode="inline",
                max_retries=0,
            )
        )
        fixed = Transport(
            TransportConfig(
                endpoint=f"{server_v1.base_url}/api/demo/envelope",
                mode="inline",
                max_retries=0,
                wire_version="1",
            )
        )
        ok = (
            v2.send({"wire": 2})
            and v1.send({"wire": 1})
            and fixed.send({"wire": 1})
        )
        result = (
            ok
            and v2.stats()["wire_version"] == 2
            and v1.stats()["wire_version"] == 1
            and fixed.stats()["wire_version"] == 1
            and len(server_v2.requests()) == 1
            and len(server_v1.requests()) == 2
        )
        v2.close()
        v1.close()
        fixed.close()
        return result
    finally:
        server_v2.stop()
        server_v1.stop()


def _self_telemetry() -> bool:
    telemetry.reset()
    server = IngestServer().start()
    try:
        if not strelton.init(f"http://{KEY}@127.0.0.1:{server.port}/demo", mode="inline"):
            return False
        strelton.capture_message("one")
        strelton.capture_message("two")
        strelton.flush(2.0)
        snapshot = strelton.get_telemetry()
        delivered = len(server.requests())
        strelton.withdraw_consent()
        strelton.capture_message("after consent withdrawal")
        after = strelton.get_telemetry()
        strelton.set_consent(["errors"])
        return (
            delivered == 2
            and snapshot["counters"].get("events_enqueued") == 2
            and snapshot["transport"].get("sent") == 2
            and snapshot["dropped_total"] == 0
            and after["drops"].get("consent") == 1
            and after["dropped_total"] >= 1
        )
    finally:
        strelton.close()
        server.stop()


def _cgroup_oom() -> bool:
    facts = cgroup_facts()
    required = {
        "version",
        "memory_limit_bytes",
        "memory_current_bytes",
        "cpu_quota_us",
        "cpu_period_us",
    }
    classified = classify_exit(137, oom_suspected=True)
    return (
        required <= set(facts)
        and facts["version"] in {1, 2}
        and classified.kind == "oom_suspected"
        and classified.oom_suspected is True
    )


def _network_down() -> bool:
    transport = Transport(
        TransportConfig(
            endpoint="http://127.0.0.1:1/api/demo/envelope",
            mode="inline",
            timeout=0.1,
            max_retries=0,
        )
    )
    started = time.monotonic()
    sent = transport.send({"event": "down"})
    elapsed = time.monotonic() - started
    stats = transport.stats()
    transport.close()
    return not sent and stats["failed"] == 1 and elapsed < 2.0


def _slow_ingest() -> bool:
    server = IngestServer(fault="slow", slow_seconds=0.5).start()
    try:
        transport = Transport(
            TransportConfig(
                endpoint=f"{server.base_url}/api/demo/envelope",
                mode="inline",
                timeout=0.1,
                max_retries=0,
            )
        )
        started = time.monotonic()
        sent = transport.send({"event": "slow"})
        elapsed = time.monotonic() - started
        stats = transport.stats()
        transport.close()
        return not sent and stats["failed"] == 1 and elapsed < 2.0
    finally:
        server.stop()


def _subprocess(name: str) -> bool:
    script = str(DRILLS / f"{name}_drill.py")
    deps = {
        "relay": ("django", "flask", "fastapi", "starlette", "httpx"),
    }.get(name, ())
    if deps:
        argv = [
            "uv",
            "run",
            "--no-project",
            "--python",
            "3.13",
            *(f"--with={dependency}" for dependency in deps),
            "python",
            script,
        ]
    else:
        argv = [sys.executable, script]
    result = subprocess.run(
        argv,
        capture_output=True,
        text=True,
        env=os.environ.copy(),
        timeout=120,
    )
    return result.returncode == 0


if __name__ == "__main__":
    raise SystemExit(main())
