import json

from strelton.runtime.notebooks import (
    detect_notebook_environment,
    is_notebook,
    notebook_job_event,
    notebook_privacy,
)


def main() -> int:
    jupyter = detect_notebook_environment({"JPY_PARENT_PID": "1"}, modules=())
    papermill = detect_notebook_environment(
        {"PAPERMILL_INPUT": "in.ipynb"},
        modules=(),
    )
    databricks = detect_notebook_environment({}, modules=("databricks",))
    unknown = detect_notebook_environment({}, modules=())
    privacy = notebook_privacy(jupyter)
    events: list[dict] = []
    event = notebook_job_event(
        "train",
        environment=databricks,
        status="ok",
        metrics={
            "cell_count": 4,
            "execution_count": 2,
            "duration_ms": 12.5,
        },
        metadata={"source": "secret", "kernel": "python3"},
        handler=events.append,
    )
    checks = {
        "jupyter": jupyter.kind == "jupyter"
        and jupyter.interactive
        and not jupyter.batch
        and jupyter.detected_by == "environment",
        "papermill": papermill.kind == "papermill"
        and papermill.batch
        and not papermill.interactive,
        "databricks": databricks.kind == "databricks"
        and databricks.detected_by == "module"
        and databricks.batch,
        "unknown": unknown.kind == "none" and not is_notebook({}, modules=()),
        "is_notebook": is_notebook({"JPY_SESSION_NAME": "x"}, modules=()),
        "privacy": not privacy.capture_source
        and not privacy.capture_outputs
        and not privacy.capture_locals
        and privacy.consent_default == "strict"
        and privacy.reason == "notebook",
        "event": event["type"] == "notebook_job"
        and event["kind"] == "databricks"
        and event["cell_count"] == 4
        and event["execution_count"] == 2
        and event["duration_ms"] == 12.5
        and event["metadata"] == {"kernel": "python3"}
        and event["privacy"]["consent_default"] == "strict"
        and events[0]["name"] == "train",
        "bad_metrics": notebook_job_event(
            "bad",
            environment=jupyter,
            metrics={"cell_count": -1, "duration_ms": float("inf")},
        )["cell_count"]
        is None,
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
