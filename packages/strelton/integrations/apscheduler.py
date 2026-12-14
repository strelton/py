from __future__ import annotations

import contextlib
import functools
import importlib
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from strelton.core.matching import match_regex_list
from strelton.runtime.jobs import CheckInStatus, capture_check_in

_GENERATED_JOB_ID = re.compile(r"[0-9a-f]{32}")
_IANA_TIMEZONE_NAME = re.compile(r"[A-Z][A-Za-z0-9._+-]*(?:/[A-Za-z0-9._+-]+)*")
_INTERVAL_UNITS = (("day", 86400), ("hour", 3600), ("minute", 60))
_PATCHED = False
_ACTIVE: Optional[APSchedulerIntegration] = None


class APSchedulerNotInstalledError(RuntimeError):
    pass


def _get_interval_schedule(seconds: float) -> Optional[dict[str, Any]]:
    for unit, unit_seconds in _INTERVAL_UNITS:
        if seconds >= unit_seconds and seconds % unit_seconds == 0:
            return {
                "type": "interval",
                "value": int(seconds // unit_seconds),
                "unit": unit,
            }
    return None


def _get_timezone_name(tz: Any) -> Optional[str]:
    name = getattr(tz, "key", None) or getattr(tz, "zone", None)
    if isinstance(name, str):
        return name if _IANA_TIMEZONE_NAME.fullmatch(name) else None

    if isinstance(tz, timezone):
        offset = tz.utcoffset(None)
        if offset is None or offset % timedelta(hours=1):
            return None
        hours = offset // timedelta(hours=1)
        return f"Etc/GMT{-hours:+d}" if hours else "UTC"

    return None


def _get_crontab_field(
    field: Any,
    all_expression: type,
    range_expression: type,
) -> Optional[str]:
    for expr in field.expressions:
        if not (type(expr) is all_expression or isinstance(expr, range_expression)):
            return None
    return str(field)


def _get_crontab_day_of_week(
    field: Any,
    all_expression: type,
    range_expression: type,
) -> Optional[str]:
    values = []
    for expr in field.expressions:
        if expr.__class__ is all_expression:
            if getattr(expr, "step", None) is None:
                return "*"
            first, last, step = 0, 6, getattr(expr, "step", None)
        elif isinstance(expr, range_expression):
            first = getattr(expr, "first", 0)
            last_value = getattr(expr, "last", None)
            last = 6 if last_value is None else last_value
            step = getattr(expr, "step", None)
        else:
            return None

        value = str(first + 1)
        if last != first:
            value += f"-{last + 1}"
        if step:
            value += f"/{step}"
        values.append(value)

    return ",".join(values)


def _get_crontab(trigger: Any) -> Optional[str]:
    expressions = importlib.import_module("apscheduler.triggers.cron.expressions")
    all_expression = expressions.AllExpression
    range_expression = expressions.RangeExpression

    fields = {field.name: field for field in trigger.fields}
    if str(fields["second"]) != "0":
        return None
    if str(fields["year"]) != "*" or str(fields["week"]) != "*":
        return None

    minute = _get_crontab_field(fields["minute"], all_expression, range_expression)
    hour = _get_crontab_field(fields["hour"], all_expression, range_expression)
    day = _get_crontab_field(fields["day"], all_expression, range_expression)
    month = _get_crontab_field(fields["month"], all_expression, range_expression)
    day_of_week = _get_crontab_day_of_week(
        fields["day_of_week"], all_expression, range_expression
    )
    if None in (minute, hour, day, month, day_of_week):
        return None
    if day != "*" and day_of_week != "*":
        return None
    return f"{minute} {hour} {day} {month} {day_of_week}"


def _get_monitor_config(trigger: Any) -> Optional[dict[str, Any]]:
    cron = importlib.import_module("apscheduler.triggers.cron")
    interval = importlib.import_module("apscheduler.triggers.interval")
    cron_trigger = cron.CronTrigger
    interval_trigger = interval.IntervalTrigger

    if getattr(trigger, "end_date", None) is not None:
        return None
    jitter = getattr(trigger, "jitter", None)
    if jitter is not None and jitter > 60:
        return None

    if isinstance(trigger, cron_trigger):
        crontab = _get_crontab(trigger)
        timezone_name = _get_timezone_name(trigger.timezone)
        if crontab is None or timezone_name is None:
            return None
        return {
            "schedule": {"type": "crontab", "value": crontab},
            "timezone": timezone_name,
        }

    if isinstance(trigger, interval_trigger):
        schedule = _get_interval_schedule(trigger.interval.total_seconds())
        if schedule is None:
            return None
        return {"schedule": schedule}

    return None


def _open_check_ins(
    integration: APSchedulerIntegration,
    executor: Any,
    job: Any,
    run_times: list[datetime],
) -> None:
    if getattr(job.func, "_strelton_monitored", False):
        return

    has_generated_id = _GENERATED_JOB_ID.fullmatch(str(job.id)) is not None
    monitor_slug = job.name if has_generated_id else str(job.id)
    if match_regex_list(monitor_slug, integration.exclude_cron_jobs):
        return

    run_time = run_times[-1]
    grace_time = job.misfire_grace_time
    if grace_time is not None and datetime.now(timezone.utc) - run_time > timedelta(
        seconds=grace_time
    ):
        return
    if getattr(executor, "_instances", {}).get(job.id, 0) >= job.max_instances:
        return

    monitor_config = _get_monitor_config(job.trigger)
    if monitor_config is None:
        return

    if not hasattr(executor, "_strelton_check_ins"):
        executor._strelton_check_ins = {}
    check_in_id = capture_check_in(
        status=CheckInStatus.IN_PROGRESS.value,
        monitor_slug=monitor_slug,
        monitor_config=monitor_config,
    )
    if check_in_id is not None:
        executor._strelton_check_ins[(job.id, run_time)] = (
            monitor_slug,
            check_in_id,
            monitor_config,
            time.monotonic(),
        )


def _close_check_in(
    executor: Any,
    job_id: str,
    run_time: datetime,
    status: str,
) -> None:
    check_ins = getattr(executor, "_strelton_check_ins", {})
    pending = check_ins.pop((job_id, run_time), None)
    if pending is None:
        return
    monitor_slug, check_in_id, monitor_config, started = pending
    capture_check_in(
        check_in_id,
        status,
        monitor_slug=monitor_slug,
        monitor_config=monitor_config,
        duration=time.monotonic() - started,
    )


def _patch_executor(integration: APSchedulerIntegration) -> None:
    global _ACTIVE, _PATCHED
    _ACTIVE = integration
    if _PATCHED:
        return
    try:
        events = importlib.import_module("apscheduler.events")
        executor_module = importlib.import_module("apscheduler.executors.base")
    except ImportError as exc:
        raise APSchedulerNotInstalledError("APScheduler is not installed") from exc
    event_job_error = events.EVENT_JOB_ERROR
    event_job_executed = events.EVENT_JOB_EXECUTED
    base_executor = executor_module.BaseExecutor

    old_submit_job = base_executor.submit_job
    old_run_job_success = base_executor._run_job_success
    old_run_job_error = base_executor._run_job_error

    @functools.wraps(old_submit_job)
    def submit_job(
        self: Any,
        job: Any,
        run_times: list[datetime],
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        if _ACTIVE is not None:
            with contextlib.suppress(Exception):
                _open_check_ins(_ACTIVE, self, job, run_times)
        try:
            return old_submit_job(self, job, run_times, *args, **kwargs)
        except BaseException:
            if _ACTIVE is not None:
                with contextlib.suppress(Exception):
                    _close_check_in(self, job.id, run_times[-1], CheckInStatus.ERROR.value)
            raise

    @functools.wraps(old_run_job_success)
    def run_job_success(
        self: Any,
        job_id: str,
        events: list[Any],
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        if _ACTIVE is not None and events:
            with contextlib.suppress(Exception):
                failed = events[-1].code != event_job_executed or any(
                    event.code == event_job_error for event in events
                )
                _close_check_in(
                    self,
                    job_id,
                    events[-1].scheduled_run_time,
                    CheckInStatus.ERROR.value if failed else CheckInStatus.OK.value,
                )
        return old_run_job_success(self, job_id, events, *args, **kwargs)

    @functools.wraps(old_run_job_error)
    def run_job_error(self: Any, job_id: str, *args: Any, **kwargs: Any) -> Any:
        if _ACTIVE is not None:
            with contextlib.suppress(Exception):
                check_ins = getattr(self, "_strelton_check_ins", {})
                run_time = next(
                    (moment for identifier, moment in check_ins if identifier == job_id),
                    None,
                )
                if run_time is not None:
                    _close_check_in(self, job_id, run_time, CheckInStatus.ERROR.value)
        return old_run_job_error(self, job_id, *args, **kwargs)

    base_executor.submit_job = submit_job
    base_executor._run_job_success = run_job_success
    base_executor._run_job_error = run_job_error
    _PATCHED = True


class APSchedulerIntegration:
    identifier = "apscheduler"

    def __init__(self, exclude_cron_jobs: Optional[list[str]] = None) -> None:
        self.exclude_cron_jobs = exclude_cron_jobs

    def setup(self) -> None:
        _patch_executor(self)

    @classmethod
    def setup_once(cls) -> None:
        cls().setup()


__all__ = [
    "APSchedulerIntegration",
    "APSchedulerNotInstalledError",
    "_get_crontab",
    "_get_interval_schedule",
    "_get_monitor_config",
    "_get_timezone_name",
]
