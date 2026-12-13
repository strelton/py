import json

from strelton.observability.continuous_profile import (
    ContinuousProfile,
    ContinuousProfileError,
    ContinuousProfiler,
    continuous_profile_event,
)
from strelton.observability.profiling import StackSample


def main() -> int:
    now = [0.0]
    profile = ContinuousProfile(
        window_seconds=10,
        max_windows=2,
        max_stacks=2,
        top_n=2,
        clock=lambda: now[0],
    )
    a = StackSample("app", "handler", 10)
    b = StackSample("app", "query", 20)
    c = StackSample("app", "render", 30)
    profile.observe(a)
    profile.observe(a)
    profile.observe(b)
    profile.observe(c)
    dropped_before_roll = profile.summary()["dropped"]
    now[0] = 10.0
    windows = profile.tick()
    profile.observe(a)
    now[0] = 20.0
    profile.tick()
    profile.observe(a)
    now[0] = 30.0
    profile.tick()
    summary = profile.summary(now=30.0)
    events: list[dict] = []
    event = continuous_profile_event(profile, handler=events.append)
    profiler = ContinuousProfiler(
        interval=0.01,
        window_seconds=1,
        clock=lambda: 0.0,
    )
    profiler.profile.observe(a)
    profiler_summary = profiler.summary()
    invalid = False
    try:
        ContinuousProfile(window_seconds=0)
    except ContinuousProfileError:
        invalid = True
    checks = {
        "drop": dropped_before_roll == 1,
        "window": len(windows) == 1
        and windows[0].counts[a] == 2
        and windows[0].counts[b] == 1
        and windows[0].dropped == 1,
        "bounded": len(profile.windows()) == 2,
        "summary": summary["window_seconds"] == 10.0
        and summary["windows"] == 2
        and summary["samples"] == 2
        and summary["unique"] == 1
        and summary["dropped"] == 0,
        "top": summary["top"][0]["count"] == 2,
        "event": event["type"] == "continuous_profile"
        and event["windows"] == 2
        and events[0]["samples"] == 2,
        "profiler": profiler_summary["samples"] == 1
        and profiler_summary["unique"] == 1,
        "invalid": invalid,
    }
    profile.reset()
    checks["reset"] = profile.summary()["samples"] == 0
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
