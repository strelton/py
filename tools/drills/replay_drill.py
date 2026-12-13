import json

from strelton.replay import EventReplay


def main() -> int:
    events = [
        {"event_id": "b", "timestamp": 2.0, "message": "second"},
        {"event_id": "a", "timestamp": 1.0, "message": "first"},
        {"event_id": "c", "timestamp": 3.0, "message": "third"},
    ]
    replay = EventReplay(events)
    seen: list[str] = []
    delivered = replay.run(seen.append)
    checks = {
        "order": [item["event_id"] for item in seen] == ["a", "b", "c"],
        "delivered": delivered == 3,
        "records": [record.sequence for record in replay.records()] == [1, 0, 2],
        "bounded": len(EventReplay(events, max_events=2).records()) == 2,
    }
    seen[0]["message"] = "mutated"
    checks["isolated"] = events[1]["message"] == "first"

    delays: list[float] = []
    EventReplay(events).run(lambda event: None, speed=1.0, sleeper=delays.append)
    checks["timing"] = delays == [1.0, 1.0]
    try:
        EventReplay(events).run(lambda event: None, speed=-1)
    except ValueError:
        checks["invalid_speed"] = True
    else:
        checks["invalid_speed"] = False
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
