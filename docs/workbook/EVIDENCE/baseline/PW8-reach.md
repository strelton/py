# PW8 reach evidence

Date: 2026-12-13

`ai/training_runs.py` adds `TrainingRunSummary`, `TrainingRunMonitor`,
`track_training_run` and `training_run`. Step time, samples, checkpoint time,
failure categories, restarts and status are aggregated per run. Failure causes
are limited to `oom`, `nan`, `timeout`, `data`, `checkpoint`, `restart` and
`other`. Events contain numbers, categories and status only.

`ai/data_loading.py` adds `DataLoadingObservation`, `DataLoadingMonitor` and
`data_loading_event`. Each observation records GPU idle time, input wait time,
batch count, worker count and starvation events. The monitor computes an idle
ratio and flags bottlenecks and starvation hints. It stores no input contents.

`ops/threat_signals.py` adds `ThreatSignal` and `ThreatSignalMonitor`. The
monitor is disabled by default. When enabled, `inspect_sql` and `inspect_url`
count matches for named SQL injection and SSRF-shaped patterns. Only pattern
names, routes, methods and counts are stored. Input values are discarded after
matching.

Package source is flat at `packages/strelton/`. Hatchling force-includes each
package entry into the wheel under `strelton/`. Drill and gate commands use
`PYTHONPATH=packages:tools` and `mypy packages/strelton`.

Drills `training-runs`, `data-loading` and `threat-signals` pass. The wheel
contains `strelton/__init__.py` and no project metadata inside the package.

Version: `strelton.__version__`, `packages/strelton/pyproject.toml`, `uv.lock`
and the hello drill report `0.5.1`.
