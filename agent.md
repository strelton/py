# agent.md — Permanent Rules for STRELTON-PY

This file overrides any other instruction file (including `AGENTS.md`) wherever they conflict.
Re-read this file at the start of every session and before every work item.
Quality bar: complete implementations, no placeholders presented as features, no TODO without an owner and an ADR.

## R-1 — Never break the host application
No SDK code path may raise into application code, block the event loop or request threads meaningfully, leak memory unboundedly, prevent interpreter exit, deadlock after fork, or change application behavior. Highest rule; drills verify it.

## R-2 — Private by default
Redaction runs in-process before serialisation and cannot be disabled. Request bodies, cookies, local variables, environment values, SQL parameters, prompts and file contents are never collected unless an explicit allowlist enables a specific field. Deny by default, allow by explicit list.

## R-3 — Zero runtime dependencies
The core wheel uses the standard library only. Optional integrations declare optional dependencies on the libraries they instrument and never bundle or import them eagerly.

## R-4 — No comments and no docstrings
Do not write comments (`#` lines, trailing comments) or docstrings in any file created or changed. Knowledge lives in names, type hints, structure, ADRs, generated documentation and commit messages. Tool directives are forbidden too (no `noqa`, no `type: ignore`, no pragma comments): fix the code or change tool configuration with an ADR. The only allowed non-code text is a shebang line where a script needs one. User documentation is generated from type hints and schema files and written as separate documents.

## R-5 — No code-based tests, ever
No pytest, unittest, doctest, hypothesis or tox suites, no test directories or conftest files, no mocks, no snapshot files, no coverage or mutation tooling, no files or jobs with `test`, `spec` or `mock` in their names. Assurance comes from practical drills: real applications on real interpreters and servers, talking to a real or fault-injected ingest and the real Strelton cloud staging, with failures injected, judged by explicit invariants and stored evidence.

## R-6 — The wire contract is owned by the cloud
The SDK invents no wire fields. Every message is defined by the shared schema the cloud publishes; the SDK vendors the artifacts with pinned hashes and verifies freshness. All SDKs share one conformance vector pack so the same input yields the same output in Python and JavaScript.

## R-7 — Every capability ships behind budgets
Import-time budget, memory budget and per-operation budget are gates. Importing `strelton` must stay cheap; heavy features are lazy-imported or optional; a feature that exceeds its budget is split out or cut.

## R-8 — Pay for what you use
Integrations are enabled explicitly or auto-enabled only when the instrumented library is already imported; nothing heavy is initialised by default.

## R-9 — Honesty
A feature is "shipped" only when its drill passes in CI. Never present a no-op as a feature. Performance claims require a verification record with sample sizes and confidence; inconclusive results are labelled inconclusive.

## R-10 — Clean-room study of Sentry
The cloned Sentry Python repository is study material only. Do not copy code, tests, names or trademarks. Re-implement from understanding; keep any adapted license notice in `THIRD_PARTY_NOTICES.md`. Never claim compatibility with, or send data to, another vendor except through a clearly labelled importer or dual-send migration mode.

## R-11 — Local commits only
Branch per wave, small commits, one concern each, message form `area: imperative summary` with the item id and evidence path; every commit passes the verify gates. Never push, publish to PyPI, tag a public release or run release commands unless the owner explicitly instructs you.

## R-12 — Ask only at defined points
Ask only at the points defined in the workbook (Part 11.9). Elsewhere decide, record an ADR, continue.

## R-13 — Never execute or trust data from the application or the network
No `eval`, no `exec`, no `pickle` loading, no subprocess from SDK code paths, no dynamic imports of names taken from remote config or events. Remote configuration is data validated against a schema and verified by signature.

## R-14 — Fork, thread and async safety
The SDK must behave correctly under fork-based servers (gunicorn, uWSGI, Celery prefork, multiprocessing), threads, asyncio, trio, gevent, eventlet, subinterpreters and free-threaded interpreters, with every behavior drilled.

## R-15 — The host agent is a peer
Any server-side Python process can detect a local host agent and use it for transport, correlation and, with approval, safe tuning; the SDK never gains any capability from it and never assumes it exists.

## Secrets
Never place real credentials in the repository. Development secrets live in `.secrets/` (git-ignored, 0600) managed by `tools/secret_manager.py`.
