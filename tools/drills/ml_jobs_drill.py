import json

from strelton.runtime.ml_jobs import (
    MLJobSummary,
    azure_ml_job,
    databricks_job,
    detect_ml_job_platform,
    ml_job_event,
    sagemaker_job,
    track_ml_job,
    vertex_job,
)


def _unknown_platform() -> None:
    with track_ml_job("unknown"):
        pass


def main() -> int:
    databricks = detect_ml_job_platform(
        {"DB_IS_DRIVER": "1", "DATABRICKS_JOB_ID": "123"}
    )
    sagemaker = detect_ml_job_platform(
        {
            "SM_CURRENT_HOST": "algo-1",
            "SM_HOSTS": '["algo-1", "algo-2"]',
            "TRAINING_JOB_NAME": "train-1",
            "SM_TRAINING_ENV": '{"secret": "hyperparameter"}',
        }
    )
    vertex = detect_ml_job_platform({"CLOUD_ML_JOB_ID": "v-1"})
    azure = detect_ml_job_platform({"AZUREML_RUN_ID": "a-1"})
    by_module = detect_ml_job_platform({}, modules=["databricks.sdk"])
    missing = detect_ml_job_platform({}, modules=["json"])

    events: list[dict] = []
    with track_ml_job(
        handler=events.append,
        env={"DB_IS_DRIVER": "true", "DATABRICKS_JOB_ID": "42"},
    ) as summary:
        summary.task(3)
        summary.worker(2)
        summary.stage()
        summary.record(100)
    tracked = events[-1]

    failed_events: list[dict] = []
    failed = False
    try:
        with databricks_job("9", handler=failed_events.append) as failed_summary:
            failed_summary.task()
            raise RuntimeError("secret failure text")
    except RuntimeError:
        failed = True
    failed_event = failed_events[-1]

    explicit_events: list[dict] = []
    for factory in (sagemaker_job, vertex_job, azure_ml_job):
        with factory("job-1", handler=explicit_events.append) as item:
            item.worker()
    explicit = explicit_events[-1]

    manual = MLJobSummary("custom", "", False)
    manual.failure(2)
    event = ml_job_event(manual)

    invalid = 0
    for call in (
        lambda: MLJobSummary("x", "", False).task(0),
        lambda: MLJobSummary("x", "", False).worker(-1),
        lambda: MLJobSummary("x", "", False).record(True),
        _unknown_platform,
        lambda: MLJobSummary("x", "", False).failure(0),
    ):
        try:
            call()
        except ValueError:
            invalid += 1

    checks = {
        "detect": databricks is not None
        and databricks.name == "databricks"
        and databricks.driver is True
        and databricks.job_id == "123"
        and sagemaker is not None
        and sagemaker.name == "sagemaker"
        and sagemaker.driver is True
        and sagemaker.job_id == "train-1"
        and vertex is not None
        and vertex.name == "vertex-ai"
        and vertex.driver is True
        and azure is not None
        and azure.name == "azure-ml"
        and azure.driver is True
        and by_module is not None
        and by_module.name == "databricks"
        and missing is None,
        "tracked": tracked["type"] == "ml_job"
        and tracked["platform"] == "databricks"
        and tracked["driver"] is True
        and tracked["job_id"] == "42"
        and tracked["tasks"] == 3
        and tracked["workers"] == 2
        and tracked["stages"] == 1
        and tracked["records"] == 100
        and tracked["status"] == "ok",
        "failure": failed
        and failed_event["status"] == "error"
        and failed_event["failures"] == 1
        and failed_event["tasks"] == 1,
        "explicit": explicit["platform"] == "azure-ml"
        and explicit["workers"] == 1,
        "manual": event["type"] == "ml_job"
        and event["failures"] == 2
        and event["status"] == "error",
        "privacy": "secret" not in json.dumps(events).lower()
        and "hyperparameter" not in json.dumps(events).lower()
        and "secret" not in json.dumps(failed_events).lower(),
        "invalid": invalid == 5,
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
