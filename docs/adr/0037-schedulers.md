# ADR-0037 — Scheduler Adapters and Catch-Up Policy

Status: accepted
Date: 2026-12-13

## Context

Workbook P-055, PCAP-J04 and PCAP-J08 require scheduler integrations for APScheduler, schedule, Celery beat and Django management commands, with catch-up, misfire and timeout policies.

## Decision

- `SchedulerPolicy` holds `catch_up`, `misfire_grace_time` and `timeout`. `SchedulerRunner` owns the last-run state and the policy.
- `should_run` returns true on the first run, false before the interval, true when due, and applies the misfire grace only when catch-up is disabled. With catch-up enabled, a long gap runs once on the next check.
- `SchedulerRunner.run` wraps the callable in a job `Monitor`, records the run time and raises `SchedulerTimeoutError` when a configured timeout is exceeded. The timeout is evaluated after the callable returns; it does not interrupt the callable.
- `SchedulerRunner.wrap` supports synchronous and asynchronous callables.
- `instrument_apscheduler` wraps callable jobs passed to `add_job`, using the job name or identifier as the check-in name. It preserves trigger, args, kwargs and options.
- `instrument_schedule`, `instrument_celery_beat` and `instrument_django_command` are explicit wrappers for those schedulers. They do not monkeypatch global modules.

## Consequences and limits

- A timeout is detected after completion, so it reports a failed check-in but cannot stop a blocking function.
- Catch-up runs once, not once per missed interval.
- APScheduler was drilled with a fake scheduler. The schedule, Celery beat and Django command adapters were drilled as wrapped callables. Real library integration remains for a staging run.
- Scheduler state is in-process; a restart starts a new catch-up baseline.
