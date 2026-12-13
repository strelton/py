import json
from contextlib import suppress

from strelton.ai.training_runs import (
    TrainingRunMonitor,
    track_training_run,
)


def main() -> int:
    events: list[dict] = []
    monitor = TrainingRunMonitor(max_runs=2, handler=events.append)
    run = monitor.start("run-1", "torch")
    run.step(10.0, samples=8)
    run.step(30.0, samples=16)
    run.checkpoint(50.0)
    run.failure("secret failure detail")
    run.restart()
    run.step(20.0, samples=4)
    run.finish()
    summary = monitor.summary()
    event = monitor.event()

    with track_training_run("run-2", "jax", handler=events.append) as tracked:
        tracked.step(5.0, samples=2)
    tracked_event = events[-1]

    with suppress(RuntimeError), track_training_run("run-3", "torch") as failed:
        failed.step(1.0)
        raise RuntimeError("secret failure detail")

    bounded = TrainingRunMonitor(max_runs=1)
    bounded.start("first")
    bounded.start("second")
    evicted = bounded.get("first") is None and bounded.get("second") is not None

    invalid = 0
    for call in (
        lambda: TrainingRunMonitor(max_runs=0),
        lambda: TrainingRunMonitor().start(""),
        lambda: TrainingRunMonitor().step("missing", 1.0),
        lambda: monitor.start("bad").step(-1.0),
        lambda: monitor.start("bad").step(1.0, samples=-1),
        lambda: monitor.start("bad").checkpoint(-1.0),
        lambda: monitor.start("bad").finish("running"),
    ):
        try:
            call()
        except ValueError:
            invalid += 1

    checks = {
        "steps": summary["steps"] == 3
        and summary["samples"] == 28
        and summary["average_step_ms"] == 20.0
        and summary["checkpoints"] == 1
        and summary["checkpoint_ms"] == 50.0
        and summary["failures"] == 1
        and summary["restarts"] == 1
        and summary["throughput"] > 0,
        "status": run.status == "ok"
        and run.last_failure_cause == "other"
        and summary["statuses"] == {"ok": 1},
        "event": event["type"] == "training_runs" and event["runs"] == 1,
        "context": tracked.status == "ok"
        and tracked_event["type"] == "training_run"
        and tracked_event["steps"] == 1,
        "failure": failed.status == "error" and failed.failures == 1,
        "bounds": evicted,
        "privacy": "secret" not in json.dumps(events).lower(),
        "invalid": invalid == 7,
    }
    monitor.reset()
    checks["reset"] = monitor.summary()["runs"] == 0
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
