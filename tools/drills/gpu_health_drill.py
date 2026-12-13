import json

from strelton.ai.gpu_health import collect_gpu_health, gpu_health_event


def provider() -> list[dict]:
    return [
        {
            "name": "A100",
            "utilization_percent": 90,
            "memory_used_bytes": 1000,
            "memory_total_bytes": 2000,
            "temperature_c": 70,
            "power_watts": 250,
            "ecc_errors": 2,
            "throttle_reasons": ["sw_power_cap", "hw_slowdown"],
            "processes": [{"pid": 123, "memory_bytes": 500}],
        },
        {
            "name": "B",
            "utilization_percent": -5,
            "memory_used_bytes": "bad",
            "temperature_c": 500,
            "power_watts": True,
            "throttle_reasons": "gpu_idle",
            "processes": [{"pid": -1}, {"pid": 7, "memory_bytes": 1}],
        },
        "not a device",
    ]


def main() -> int:
    devices = collect_gpu_health(provider)
    events: list[dict] = []
    event = gpu_health_event(devices, handler=events.append)
    default = collect_gpu_health()
    checks = {
        "count": len(devices) == 2,
        "first": devices[0].index == 0
        and devices[0].name == "A100"
        and devices[0].utilization_percent == 90.0
        and devices[0].memory_used_bytes == 1000
        and devices[0].memory_total_bytes == 2000
        and devices[0].temperature_c == 70.0
        and devices[0].power_watts == 250.0
        and devices[0].ecc_errors == 2
        and devices[0].throttle_reasons == ("sw_power_cap", "hw_slowdown")
        and devices[0].processes == ({"pid": 123, "memory_bytes": 500},),
        "clamped": devices[1].index == 1
        and devices[1].utilization_percent is None
        and devices[1].memory_used_bytes is None
        and devices[1].temperature_c is None
        and devices[1].power_watts is None
        and devices[1].throttle_reasons == ("gpu_idle",)
        and devices[1].processes == ({"pid": 7, "memory_bytes": 1},),
        "event": event["type"] == "gpu_health"
        and event["count"] == 2
        and events[0]["devices"][0]["name"] == "A100",
        "default": isinstance(default, tuple),
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
