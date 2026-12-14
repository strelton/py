# 0089 — Runtime cases for feasible edge cases

Status: accepted
Date: 2026-12-14

## Context

The edge-case ledger marked several workbook cases partial because no drill
exercised them. Four of those cases can run deterministically in this sandbox:
symlinked module frames, warnings turned into errors, MemoryError capture and
multiprocessing spawn/forkserver children.

## Decision

`tools/drills/edge_runtime_drill.py` runs each case in an isolated subprocess
and checks the event produced by the SDK:

- a module imported through a symlink still contributes a frame;
- a warning promoted to an exception is captured, and a 1,000-warning flood
  does not break capture;
- a simulated MemoryError is captured without a secondary failure;
- `spawn` and `forkserver` children initialize the SDK and capture an
  exception.

The ledger records `edge-runtime` on the matching rows. Cases that still need
an unavailable environment, such as Windows/macOS spawn, editable-install
matrices, gevent, PyPy, subinterpreters or a GPU, stay `partial`.

## Consequences

- Covered edge cases rise from 43 to 45.
- Partial edge cases fall from 11 to 9.
- The drill runs in subprocesses, so a crash in one case cannot take down the
  suite.
- Environment-specific cases remain visible as partial instead of being
  claimed as covered.
