import json

from strelton.ai.data_loading import (
    DataLoadingMonitor,
    data_loading_event,
)


def main() -> int:
    events: list[dict] = []
    monitor = DataLoadingMonitor(min_workers=2, handler=events.append)
    idle = monitor.record(
        "train-loader",
        gpu_idle_ms=80.0,
        input_wait_ms=20.0,
        batches=10,
        workers=4,
    )
    starved = monitor.record(
        "eval-loader",
        gpu_idle_ms=10.0,
        input_wait_ms=90.0,
        batches=4,
        workers=1,
        starvation_events=2,
    )
    summary = monitor.summary()
    event = monitor.event()
    single = data_loading_event(idle)

    invalid = 0
    for call in (
        lambda: DataLoadingMonitor(bottleneck_ratio=1.1),
        lambda: DataLoadingMonitor(min_workers=0),
        lambda: DataLoadingMonitor(max_sources=0),
        lambda: monitor.record("", gpu_idle_ms=1, input_wait_ms=1, batches=1, workers=1),
        lambda: monitor.record("x", gpu_idle_ms=-1, input_wait_ms=1, batches=1, workers=1),
        lambda: monitor.record("x", gpu_idle_ms=1, input_wait_ms=1, batches=-1, workers=1),
        lambda: monitor.record("x", gpu_idle_ms=1, input_wait_ms=1, batches=1, workers=-1),
    ):
        try:
            call()
        except ValueError:
            invalid += 1

    checks = {
        "bottleneck": idle.bottleneck
        and idle.gpu_idle_ratio == 0.8
        and idle.status == "bottleneck"
        and not idle.starvation_hint,
        "starvation": starved.starvation_hint
        and not starved.bottleneck
        and starved.status == "bottleneck",
        "summary": summary["sources"] == 2
        and summary["bottlenecks"] == 1
        and summary["starvation_hints"] == 1
        and summary["gpu_idle_ms"] == 90.0
        and summary["input_wait_ms"] == 110.0
        and summary["gpu_idle_ratio"] == 0.45
        and summary["workers"] == 5,
        "event": event["type"] == "data_loading" and event["sources"] == 2,
        "single": single["type"] == "data_loading" and single["source"] == "train-loader",
        "privacy": "select" not in json.dumps(events).lower(),
        "invalid": invalid == 7,
    }
    monitor.reset()
    checks["reset"] = monitor.summary()["sources"] == 0
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
