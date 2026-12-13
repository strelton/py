# ADR-0028 — Sessions and Release Health Inputs

Status: accepted
Date: 2026-12-13

## Context

Workbook P-047 and PCAP-S01 to S05 require request-mode sessions with ok, errored and crashed outcomes; process-mode sessions with crash detection through a persisted marker; crash-free rate inputs per release and environment; adoption tracking through release and version fields; and session sampling with consent gating.

## Decision

- `strelton.sessions` provides `request_session`, `process_session`, `capture_session` and a `Session` context manager. A session event has `event_type: "session"`, a session identifier, mode, status, duration, error count and optional sanitised attributes.
- Request-mode sessions finish with `ok` when the context exits normally, `errored` when an `Exception` escapes, and `crashed` when a non-`Exception` `BaseException` such as `SystemExit` escapes.
- Process-mode sessions write a JSON marker with the session identifier, name, start time, pid, release and environment. A clean exit removes the marker. A later process that finds a marker emits a `crashed` session for the previous process before writing its own marker.
- Marker directories default to `STRELTON_QUEUE_DIR/strelton-sessions` or the system temporary directory. Directories use mode 0700 and marker files use mode 0600.
- `SessionSampler` samples sessions with a bounded rate. A sampled-out session sends no event. Sampling state is local to the process.
- Session events use the `sessions` consent category. Withdrawing that category prevents delivery.
- The existing event enrichment adds release, environment and SDK version. The cloud computes crash-free rates and adoption from these fields.
- `Session` also works as a sync or async decorator; each invocation gets a fresh session identifier.

## Consequences and limits

- Crash detection happens on the next process start. If a crashed process never starts again, no crashed event is produced from its marker.
- Two concurrent processes using the same session name and marker directory overwrite each other's marker. Callers should use unique process names.
- Session sampling does not override for errors. A sampled-out errored session is not sent.
- Request-mode sessions do not replace exception capture. A web integration can capture the exception separately and still record the session outcome.
- Automatic framework session integration remains future framework work.
