# ADR 0059 — Performance loop detection and explanation

Status: accepted (2026-12-13)

## Context

P-070 requires the first D-LOOP drills for detection and explanation only.
Later waves add proposals, verification and automatic application. The first
version must rank findings by impact and confidence, explain evidence, and
never mutate configuration.

## Decision

`strelton.performance_loop` exposes `PerfFinding` and detectors for worker
starvation, memory pressure, pool saturation, N+1 queries, blocking async
stalls, missing cache, leaky workers and cold starts. Findings carry impact,
confidence, evidence, a risk class and a textual proposal. `rank_findings`
orders by `impact * confidence`; `explain` renders a stable operator-facing
sentence.

The detectors are pure: they accept measured inputs and return findings. They
do not apply changes. `strelton.profiling` adds a sampling profiler and a
`sys.monitoring` counter used to measure overhead.

## Consequences

- D-LOOP-001 to D-LOOP-008 are proven by `performance-loop` drill.
- Proposals are advisory; D-LOOP-013 and D-LOOP-014 remain future work.
- Profilers are opt-in and bounded.
