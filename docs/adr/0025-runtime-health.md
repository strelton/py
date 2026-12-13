# ADR-0025 — Runtime Health Facts

Status: accepted
Date: 2026-12-13

## Context

Workbook P-046 and PCAP-H01, H03, H05, H06 and H10 require event-loop lag, GC callbacks, memory and descriptor facts, cgroup limits and interpreter facts. These facts are local observations; the SDK does not change runtime settings or kill workers.

## Decision

- `strelton.health.interpreter_facts()` reports implementation, version, free-threading state, JIT state where the interpreter exposes it, and a bounded list of loaded extension modules.
- `strelton.health.memory_facts()` reads `/proc/self/status` for RSS, peak RSS and thread count, and counts file descriptors and sockets in `/proc/self/fd`. Missing files return `None`; a missing value is not treated as zero.
- `strelton.health.cgroup_facts()` reads cgroup v2 `memory.max`, `memory.current`, `cpu.max` and `cpu.stat`, with a cgroup v1 fallback. It reports memory headroom and throttling counters. It does not read process memory or modify limits.
- `strelton.health.GCMonitor` registers a `gc.callbacks` observer, measures pause durations per generation and reports collection and collected-object deltas. It removes its callback on stop and does not retain object references.
- `strelton.health.LoopLagMonitor` schedules a heartbeat on the running asyncio loop and records a bounded histogram of lag in milliseconds. It never creates a thread.
- `strelton.health.snapshot()` combines the interpreter, memory, cgroup and cumulative GC facts into a JSON-serialisable mapping.
- The monitors are explicit opt-ins. Importing `strelton.health` does not start a task, register a callback or read `/proc`.

## Consequences and limits

- Memory, descriptor, socket and cgroup facts depend on Linux `/proc` and `/sys`. Other platforms return `None` for unavailable fields.
- The cgroup v1 fallback assumes the conventional `/sys/fs/cgroup/memory` and `/sys/fs/cgroup/cpu` mounts. A container runtime with a different mount layout needs a future resolver.
- `LoopLagMonitor` measures the loop it is started on. It does not measure uvloop differently; uvloop exposes the same asyncio loop API.
- The histogram is local. Wiring health facts into the event pipeline and the health snapshot on errors remains P-063.
- Free-threading and JIT detection are best-effort and return `None` or `False` when the interpreter does not expose the flag.
