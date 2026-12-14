# 0090 — Expanded edge-runtime matrix

Status: accepted
Date: 2026-12-14

## Context

The first `edge-runtime` pass covered four feasible cases. The remaining
partial rows were blocked by missing environments, but most of those
environments could be provided without changing the SDK: editable installs,
forking, gevent, PyPy, subinterpreters, pytest and a Docker container.

## Decision

Extend `tools/drills/edge_runtime_drill.py` with isolated cases for:

- an editable `.pth` install through a relocated symlink;
- fork inside a worker thread;
- double fork with `setsid`;
- gevent monkey patching after the SDK imported `ssl` and `threading`;
- PyPy 3.11 import, init and capture;
- an isolated `_interpreters` subinterpreter;
- a pytest-hosted user test;
- a Docker container with a read-only repository mount.

The Docker case skips when no daemon or image is available. The ledger marks a
case covered only when the drill actually exercised it.

## Consequences

- Covered edge cases rise from 45 to 52.
- Partial edge cases fall from 9 to 2.
- The two remaining rows need Windows/macOS spawn semantics and a real
  GPU/NCCL environment; neither can be produced on this Linux CPU host.
- The drill is slower but still subprocess-isolated.
