# 0076 — Data operations and distributed job summaries

## Context

PW7 adds opt-in timing summaries for pandas and polars and count-only summaries
for Spark, Ray and Dask jobs. DataFrames can contain personal data, and job
payloads can be large. Telemetry must not retain rows, schemas, query text or
job data. Sampling must be available to bound overhead.

## Decision

`strelton.runtime.data_jobs` adds `DataOperationMonitor`,
`instrument_data_operation`, `JobSummary`, `track_job`, `spark_job`, `ray_job`
and `dask_job`.

`DataOperationMonitor` records library, operation, duration, row count and
status. It supports a `sample_rate` from zero to one and a bounded operation
list. `instrument_data_operation` wraps synchronous and asynchronous functions.
It counts list, tuple, set, dict and sized results unless the caller supplies a
row counter. Errors are recorded once with status `error`.

`track_job` yields a `JobSummary` with counters for tasks, stages, partitions,
records and failures. Exceptions mark the job as failed and increment the
failure count. `spark_job`, `ray_job` and `dask_job` set the runtime name. Events
contain counts, status and duration only.

## Consequences

- Data telemetry is opt-in and can be sampled.
- Row counts are derived from result size, not from reading row contents.
- Distributed job events contain no task payloads or data.
- Sampling at zero drops every operation and records the dropped count.
