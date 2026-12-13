import json

from strelton.ai.ml_runtime import MLRuntimeMonitor, detect_ml_runtimes


def main() -> int:
    available = detect_ml_runtimes(("torch", "tensorflow", "jax"))
    events: list[dict] = []
    monitor = MLRuntimeMonitor(max_frameworks=2, handler=events.append)
    torch = monitor.record(
        "torch",
        cuda_available=True,
        device_count=2,
        devices=("cuda:0", "cuda:1"),
        compilation_count=3,
        recompilation_count=1,
        dataloader_workers=4,
        dataloader_starvation=2,
        version="2.5.0",
    )
    monitor.record("jax", device_count=1, compilation_count=0)
    monitor.oom("torch", allocated_bytes=1024, reserved_bytes=2048)
    monitor.oom("torch", allocated_bytes=512)
    summary = monitor.summary()
    event = monitor.event()

    bounded = MLRuntimeMonitor(max_frameworks=1)
    bounded.record("torch", device_count=1)
    bounded.record("jax", device_count=1)

    invalid = 0
    for call in (
        lambda: MLRuntimeMonitor(max_frameworks=0),
        lambda: monitor.record("", device_count=1),
        lambda: monitor.record("torch", device_count=-1),
        lambda: monitor.oom("torch", allocated_bytes=-1),
    ):
        try:
            call()
        except ValueError:
            invalid += 1

    checks = {
        "detect": len(available) == 3
        and [item.framework for item in available] == ["torch", "tensorflow", "jax"]
        and all(isinstance(item.available, bool) for item in available),
        "record": torch.cuda_available
        and torch.device_count == 2
        and torch.devices == ("cuda:0", "cuda:1")
        and torch.compilation_count == 3
        and torch.recompilation_count == 1
        and torch.version == "2.5.0",
        "oom": summary["oom"] == 2
        and summary["frameworks"] == 2
        and summary["cuda"] == 1
        and summary["devices"] == 3
        and summary["compilations"] == 3
        and summary["recompilations"] == 1
        and summary["dataloader_starvation"] == 2,
        "last_oom": summary["runtime"][0]["oom_count"] == 2
        and summary["runtime"][0]["last_oom_allocated_bytes"] == 512
        and summary["runtime"][0]["last_oom_reserved_bytes"] == 2048,
        "event": event["type"] == "ml_runtime"
        and "secret" not in json.dumps(event).lower()
        and events[0]["type"] == "ml_runtime",
        "bounded": bounded.summary()["frameworks"] == 1
        and bounded.summary()["runtime"][0]["framework"] == "jax",
        "invalid": invalid == 4,
    }
    monitor.reset()
    checks["reset"] = monitor.summary()["frameworks"] == 0
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
