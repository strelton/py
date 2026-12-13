import json
import threading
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
        checks.update(_real_libraries())
    finally:
        strelton.close()
        server.stop()
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _real_libraries() -> dict[str, bool]:
    checks: dict[str, bool] = {}
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
    except ImportError:
        checks["apscheduler_real"] = False
    else:
        ran = threading.Event()
        scheduler = BackgroundScheduler()
        instrument_apscheduler(scheduler)
        scheduler.add_job(
            ran.set,
            "interval",
            seconds=0.05,
            id="real-apscheduler",
        )
        scheduler.start()
        checks["apscheduler_real"] = ran.wait(2.0)
        scheduler.shutdown(wait=False)

    try:
        import schedule as schedule_library
    except ImportError:
        checks["schedule_real"] = False
    else:
        ran = threading.Event()
        job = instrument_schedule(
            ran.set,
            name="real-schedule",
            schedule="every 0.05 seconds",
        )
        schedule_library.every(0.05).seconds.do(job)
        deadline = time.monotonic() + 2.0
        while not ran.is_set() and time.monotonic() < deadline:
            schedule_library.run_pending()
            time.sleep(0.01)
        schedule_library.clear()
        checks["schedule_real"] = ran.is_set()

    try:
        from celery import Celery
    except ImportError:
        checks["celery_real"] = False
    else:
        app = Celery("strelton-drill", broker="memory://")

        @app.task
        def real_task() -> int:
            return 42

        wrapped = instrument_celery_beat(
            real_task.run,
            name="real-celery",
            schedule="crontab",
        )
        checks["celery_real"] = wrapped() == 42

    try:
        from django.core.management.base import BaseCommand
    except ImportError:
        checks["django_real"] = False
    else:
        class Command(BaseCommand):
            def handle(self, *args: object, **options: object) -> str:
                return "ok"

        wrapped = instrument_django_command(Command().handle, name="real-django")
        checks["django_real"] = wrapped() == "ok"
    return checks


def _check_ins(server: IngestServer) -> list[dict[str, object]]:
    return [
        payload
        for request in server.requests()
        if isinstance(payload := request.get("payload"), dict)
        and payload.get("type") == "check_in"
    ]


if __name__ == "__main__":
    raise SystemExit(main())
