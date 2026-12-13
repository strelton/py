# ADR-0050 — Memory Growth and OOM Prediction

Status: accepted
Date: 2026-12-13

## Context

Workbook P-063 and PCAP-H04/H11 require memory growth heuristics, OOM prediction and a health snapshot on errors.

## Decision

- `MemoryMonitor` records bounded RSS, traced memory and GC object samples.
- RSS comes from `/proc/self/status` `VmRSS`; callers may supply a value for tests or containers.
- `growth` reports absolute growth and bytes per second between the first and last sample.
- `predict_oom` compares the latest RSS with a configured limit and estimates seconds to the limit from the growth rate. Risk is high at 90 percent or within 60 seconds, medium at 70 percent or within 300 seconds.
- `snapshot(event="error")` returns the latest sample, growth, OOM prediction and sample count.

## Consequences and limits

- `MemoryMonitor(detect_limit=True)` reads cgroup v2 or v1 memory limits; explicit limits still win.
- A single sample gives no trend, and a falling trend is treated as no OOM estimate.
- GC object counting can be expensive on large heaps.
- The monitor does not install an exception hook or capture dumps.
