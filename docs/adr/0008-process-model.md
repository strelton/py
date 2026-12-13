# ADR-0008 — Process Model and Fork Handling

Status: accepted
Date: 2026-12-13

## Context

Workbook 3.5 requires process model detection, fork handling through `os.register_at_fork`, and per-process identity and sequence numbers.

## Decision

- `strelton.process` exposes `ProcessIdentity`, `detect_process_model`, `process_identity`, `refresh_identity`, `next_sequence` and `install_fork_handler`.
- Detection uses environment markers: serverless (Lambda, Cloud Functions, Cloud Run, Vercel), prefork (gunicorn, uwsgi), container (Kubernetes, Heroku), otherwise single.
- Identity holds pid, ppid, a per-process uuid4 hex id, a boot id and the model.
- The sequence is a lock-protected per-process counter.
- `install_fork_handler` registers one `after_in_child` callback. It reinitialises the lock, regenerates identity, resets the sequence to zero and calls user callbacks with exception isolation.
- `process_identity` refreshes lazily if the pid changed without a registered callback.

## Consequences and limits

- On platforms without `os.register_at_fork`, refresh is lazy through pid comparison.
- Forking a multi-threaded process remains unsafe in general. The handler resets our lock but cannot repair the host.
- Model detection is heuristic; callers can supply their own identity downstream.
