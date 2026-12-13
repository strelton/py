# 0080 — Cloud ML job wrappers

## Context

PW8 covers Databricks, SageMaker, Vertex AI and Azure ML jobs. These platforms
already emit environment markers, but the SDK had only generic job tracking and
notebook detection. The required output is driver and task summaries with counts
and durations only, never data, hyperparameters or environment values.

## Decision

`strelton.runtime.ml_jobs` adds `MLJobPlatform`, `MLJobSummary`,
`detect_ml_job_platform`, `track_ml_job`, `ml_job_event`, and the
`databricks_job`, `sagemaker_job`, `vertex_job` and `azure_ml_job` wrappers.

Detection uses known environment markers, then loaded module names as a fallback.
The platform result carries the name, driver flag and a bounded job id. Wrappers
emit one `ml_job` event with task, worker, stage and record counts, failure count,
status and duration. A raised exception marks the run as errored and is
re-raised. Environment values are never copied into events.

## Consequences

- Four cloud ML platforms share one bounded summary shape.
- Driver detection is available for Databricks and SageMaker.
- Failures are counted and the original exception is preserved.
- The `ml-jobs` drill checks detection, wrappers, failure paths, invalid counts
  and absence of environment values and hyperparameters.
