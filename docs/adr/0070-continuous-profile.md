# 0070 — Continuous profiling windows

## Context

PW7 adds continuous profiling. The existing sampling profiler keeps one
unbounded counter set for the process lifetime. Operators need recent windows,
bounded memory and a stable summary without source text, local values or
payloads. The profiler must work on hosts where `sys.monitoring` is absent.

## Decision

`strelton.observability.continuous_profile` adds `ContinuousProfile`. It groups
`StackSample` records into fixed windows, caps unique stacks per window, counts
dropped samples and retains only the configured number of windows. A summary
merges retained windows and the current window into sample, unique and top-stack
counts. The clock is injectable, so drills rotate windows without sleeping.

`SamplingProfiler` accepts an optional observer callable. `ContinuousProfiler`
wires that observer to `ContinuousProfile.observe` and keeps the existing
sampling thread, interval, depth and stop behaviour. `continuous_profile_event`
emits only counts, window boundaries and top stacks.

## Consequences

- Memory stays bounded by `max_windows`, `max_stacks` and `top_n`.
- Recent windows roll out instead of growing forever.
- A slow consumer cannot force source text or local values into the profile.
- The clock injection keeps the drill deterministic.
- The observer is optional, so existing profiler callers are unchanged.
