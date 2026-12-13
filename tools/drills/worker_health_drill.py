import json

from strelton.worker_health import WorkerHealth


def main() -> int:
    health = WorkerHealth("gunicorn", workers=4, max_requests=1000)
    checks = {"initial": health.snapshot()["status"] == "ok"}
    health.record_recycle()
    checks["degraded"] = health.snapshot()["status"] == "degraded"
    health.record_timeout()
    health.record_timeout()
    health.record_timeout()
    checks["unhealthy"] = health.snapshot()["status"] == "unhealthy"
    health.record_kill()
    health.record_restart()
    health.set_workers(3)
    snapshot = health.snapshot()
    checks["counts"] = (
        snapshot["workers"] == 3
        and snapshot["timeouts"] == 3
        and snapshot["kills"] == 1
        and snapshot["restarts"] == 1
    )
    checks["no_payload"] = "pid" not in json.dumps(snapshot).lower()
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
