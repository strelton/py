import json
import time

from ingest.simulator import IngestServer

import strelton
from strelton.schedulers import (
    SchedulerPolicy,
    SchedulerRunner,
    SchedulerTimeoutError,
    instrument_apscheduler,
    instrument_celery_beat,
    instrument_django_command,
    instrument_schedule,
)

KEY = "bra_test_" + "s" * 24


class FakeScheduler:
    def __init__(self) -> None:
        self.jobs: list[dict[str, object]] = []

    def add_job(self, func, trigger=None, **options):
        self.jobs.append({"func": func, "trigger": trigger, **options})
        return func


def main() -> int:
    server = IngestServer().start()
    dsn = f"http://{KEY}@127.0.0.1:{server.port}/demo"
    checks: dict[str, bool] = {}
    try:
        checks["init"] = strelton.init(dsn=dsn, mode="inline")

        scheduler = FakeScheduler()
        instrument_apscheduler(scheduler)
        scheduler.add_job(
            lambda: None,
            "interval",
            id="nightly",
            name="Nightly report",
        )
        scheduler.jobs[0]["func"]()
        checks["apscheduler"] = len(scheduler.jobs) == 1 and scheduler.jobs[0][
            "trigger"
        ] == "interval"

        instrument_schedule(
            lambda: None,
            name="schedule-job",
            schedule="every day",
        )()
        instrument_celery_beat(
            lambda: None,
            name="celery-beat-job",
            schedule="crontab",
        )()
        instrument_django_command(
            lambda: None,
            name="django-command",
        )()
        strelton.flush(2.0)
        events = _check_ins(server)
        names = {event.get("check_in_id") for event in events}
        checks["adapters"] = {
            "Nightly report",
            "schedule-job",
            "celery-beat-job",
            "django-command",
        }.issubset(names)

        runner = SchedulerRunner(
            SchedulerPolicy(catch_up=False, misfire_grace_time=10)
        )
        checks["first"] = runner.should_run("job", 60, now=0) is True
        runner.record("job", now=0)
        checks["too_soon"] = runner.should_run("job", 60, now=30) is False
        checks["due"] = runner.should_run("job", 60, now=60) is True
        runner.record("job", now=60)
        checks["missed"] = runner.should_run("job", 60, now=140) is False
        checks["grace"] = runner.should_run("job", 60, now=130) is True

        catch_up = SchedulerRunner(SchedulerPolicy(catch_up=True))
        catch_up.record("job", now=0)
        checks["catch_up"] = catch_up.should_run("job", 60, now=600) is True

        timeout = SchedulerRunner(SchedulerPolicy(timeout=0.01))
        timed_out = False
        try:
            timeout.run("slow-job", lambda: time.sleep(0.03))
        except SchedulerTimeoutError:
            timed_out = True
        strelton.flush(2.0)
        slow_events = [
            event
            for event in _check_ins(server)
            if event.get("check_in_id") == "slow-job"
        ]
        checks["timeout"] = timed_out and any(
            event.get("status") == "error" for event in slow_events
        )
    finally:
        strelton.close()
        server.stop()
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _check_ins(server: IngestServer) -> list[dict[str, object]]:
    return [
        payload
        for request in server.requests()
        if isinstance(payload := request.get("payload"), dict)
        and payload.get("type") == "check_in"
    ]


if __name__ == "__main__":
    raise SystemExit(main())
