import json

from strelton.health_alarms import AlarmRule, HealthAlarms


def main() -> int:
    events: list[dict] = []
    alarms = HealthAlarms(
        [
            AlarmRule("memory", "rss_mb", 500, "above", cooldown_seconds=10),
            AlarmRule("workers", "workers", 1, "below", cooldown_seconds=10),
        ],
        handler=events.append,
    )
    first = alarms.check({"rss_mb": 600, "workers": 0}, now=100)
    checks = {
        "fired": len(first) == 2 and events[-1]["type"] == "health_alarm",
        "names": {event["name"] for event in first} == {"memory", "workers"},
    }
    checks["cooldown"] = alarms.check({"rss_mb": 700, "workers": 0}, now=105) == []
    checks["rearm"] = len(alarms.check({"rss_mb": 700}, now=120)) == 1
    checks["quiet"] = alarms.check({"rss_mb": 100, "workers": 4}, now=200) == []
    checks["missing"] = alarms.check({}, now=300) == []
    try:
        AlarmRule("bad", "x", 1, "sideways")
    except ValueError:
        checks["invalid"] = True
    else:
        checks["invalid"] = False
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
