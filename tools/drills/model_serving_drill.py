import json

from strelton.ai.model_serving import (
    collect_model_serving_health,
    detect_model_serving,
    instrument_model_serving,
    model_serving_event,
)


def main() -> int:
    vllm = detect_model_serving({"VLLM_PORT": "8000"}, modules=())
    ray = detect_model_serving({}, modules=("ray.serve",))
    unknown = detect_model_serving({}, modules=())
    health = collect_model_serving_health(
        {
            "queue_depth": "3",
            "batch_size": 4,
            "tokens_per_second": 12.5,
            "time_to_first_token_ms": -2,
            "gpu_memory_bytes": 1024,
            "requests_total": 7,
            "errors_total": 1,
            "metadata": {"model": "tiny", "token": 123},
        },
        platform="vllm",
    )
    events: list[dict] = []
    event = model_serving_event(health, handler=events.append)
    calls: list[dict] = []
    with instrument_model_serving("generate", platform="vllm", handler=calls.append) as call:
        call.set("tokens", 5)
    try:
        with instrument_model_serving("fail", platform="vllm", handler=calls.append):
            raise RuntimeError("serving failed")
    except RuntimeError:
        pass
    checks = {
        "vllm": vllm.name == "vllm" and vllm.detected_by == "environment",
        "ray": ray.name == "ray-serve" and ray.detected_by == "module",
        "unknown": unknown.name == "unknown" and unknown.detected_by == "none",
        "health": health.queue_depth == 3
        and health.batch_size == 4.0
        and health.tokens_per_second == 12.5
        and health.time_to_first_token_ms is None
        and health.gpu_memory_bytes == 1024
        and health.requests_total == 7
        and health.errors_total == 1,
        "metadata": health.metadata == {"model": "tiny", "token": "123"},
        "event": event["type"] == "model_serving_health"
        and events[0]["platform"] == "vllm",
        "call": calls[0]["type"] == "model_serving"
        and calls[0]["status"] == "ok"
        and calls[0]["metrics"] == {"tokens": 5}
        and calls[0]["duration_ms"] >= 0,
        "error": calls[1]["status"] == "error",
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
