# PW8 cloud ML jobs evidence

Date: 2026-12-13

`runtime/ml_jobs.py` adds `MLJobPlatform`, `MLJobSummary`,
`detect_ml_job_platform`, `track_ml_job`, `ml_job_event`, and the
`databricks_job`, `sagemaker_job`, `vertex_job` and `azure_ml_job` wrappers.

Detection uses known environment markers, then loaded module names as a fallback.
The platform result carries the name, driver flag and a bounded job id. Wrappers
emit one `ml_job` event with task, worker, stage and record counts, failure count,
status and duration. A raised exception marks the run as errored and is
re-raised. Environment values are never copied into events.

The `ml-jobs` drill checks Databricks, SageMaker, Vertex AI and Azure ML
detection, module fallback, driver flags, auto and explicit wrappers, failure
status, invalid counts and absence of environment values and hyperparameters.

Version: `strelton.__version__`, `packages/strelton/pyproject.toml`, `uv.lock`
and the hello drill report `0.5.3`.
