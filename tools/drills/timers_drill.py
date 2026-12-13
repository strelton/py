import json
from datetime import datetime

from strelton.runtime.timers import CronSchedule, parse_cron, timer_event


def main() -> int:
    every_five = parse_cron("*/5 * * * *")
    checks = {
        "five": every_five.matches(datetime(2026, 12, 13, 10, 5)),
        "five_no": not every_five.matches(datetime(2026, 12, 13, 10, 6)),
        "weekday": parse_cron("0 9 * * 1-5").matches(datetime(2026, 12, 14, 9, 0)),
        "weekend": not parse_cron("0 9 * * 1-5").matches(
            datetime(2026, 12, 13, 9, 0)
        ),
        "sunday": parse_cron("0 0 * * 7").matches(datetime(2026, 12, 13, 0, 0)),
        "list": parse_cron("1,3,5 * * * *").matches(
            datetime(2026, 12, 13, 10, 3)
        ),
        "step_base": parse_cron("5/15 * * * *").matches(
            datetime(2026, 12, 13, 10, 20)
        ),
        "dom": parse_cron("0 0 1 * *").matches(datetime(2026, 12, 1, 0, 0)),
        "dom_no": not parse_cron("0 0 1 * *").matches(
            datetime(2026, 12, 2, 0, 0)
        ),
        "next": every_five.next_after(datetime(2026, 12, 13, 10, 6))
        == datetime(2026, 12, 13, 10, 10),
    }
    try:
        parse_cron("bad")
        checks["invalid"] = False
    except ValueError:
        checks["invalid"] = True
    try:
        parse_cron("60 * * * *")
        checks["range"] = False
    except ValueError:
        checks["range"] = True
    events: list[dict] = []
    event = timer_event(
        "nightly",
        "0 2 * * *",
        source="systemd",
        last_run=datetime(2026, 12, 12, 2, 0),
        next_run=datetime(2026, 12, 14, 2, 0),
        handler=events.append,
    )
    checks["event"] = (
        event["type"] == "timer"
        and event["source"] == "systemd"
        and events[0]["next_run"].startswith("2026-12-14")
    )
    checks["schedule"] = (
        isinstance(every_five, CronSchedule)
        and every_five.expression == "*/5 * * * *"
    )
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
