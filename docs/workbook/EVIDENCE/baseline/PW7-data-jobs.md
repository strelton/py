# PW7 data operations and job evidence

Date: 2026-12-13

`runtime/data_jobs.py` adds `DataOperationMonitor`, `instrument_data_operation`,
`JobSummary`, `track_job`, `spark_job`, `ray_job` and `dask_job`.

`DataOperationMonitor` records library, operation, duration, row count and
status. It supports a `sample_rate` from zero to one and a bounded operation
list. `instrument_data_operation` wraps synchronous and asynchronous functions.
It counts list, tuple, set, dict and sized results unless the caller supplies a
row counter. Errors are recorded once with status `error`.

`track_job` yields a `JobSummary` with counters for tasks, stages, partitions,
records and failures. Exceptions mark the job as failed and increment the
failure count. `spark_job`, `ray_job` and `dask_job` set the runtime name.
Events contain counts, status and duration only.

The `data-jobs` drill checks sampling, row counts, asynchronous calls, job
counters, exception accounting, privacy, invalid inputs and reset. It passes.

Version: `strelton.__version__`, `packages/strelton/pyproject.toml`, `uv.lock`
and the hello drill report `0.5.0`.
