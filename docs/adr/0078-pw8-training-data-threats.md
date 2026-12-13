# 0078 — Training runs, data loading and threat signals

## Context

PW8 extends reach into training jobs, input pipelines and framework threat
hints. Training jobs expose step timing, throughput, checkpoint cost, failure
categories and restarts. Input pipelines expose GPU idle time and worker
starvation. Framework requests can carry SQL injection and SSRF-shaped input.
Payloads, weights, rows and URLs must never be retained.

## Decision

`strelton.ai.training_runs` adds `TrainingRunSummary`,
`TrainingRunMonitor`, `track_training_run` and `training_run`. Step timing,
sample counts, checkpoint timing, failure categories and restart counts are
aggregated per run. Failure causes are restricted to a small category set.
Events contain numbers, category names and status only.

`strelton.ai.data_loading` adds `DataLoadingObservation`,
`DataLoadingMonitor` and `data_loading_event`. Each observation records GPU idle
time, input wait time, batch count, worker count and starvation events. The
monitor computes an idle ratio and flags bottlenecks and starvation hints. It
stores no input contents.

`strelton.ops.threat_signals` adds `ThreatSignal` and `ThreatSignalMonitor`.
The monitor is disabled by default. When enabled, `inspect_sql` and
`inspect_url` count matches for named SQL injection and SSRF-shaped patterns.
Only pattern names, route names, methods and counts are stored. The input value
is discarded after matching.

## Consequences

- Training and input telemetry is numeric or category-only.
- Threat counters are opt-in and bounded by route count.
- No data, weights, rows, URLs, statements or exception messages leave the
  process.
- Drills `training-runs`, `data-loading` and `threat-signals` check the
  invariants and payload absence.
