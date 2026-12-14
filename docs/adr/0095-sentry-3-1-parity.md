# 0095 — Sentry 3.1.0 parity

Status: accepted
Date: 2026-12-14

## Context

The cloned reference SDK is at 3.1.0. Its changelog adds APScheduler cron
monitoring, request attributes at HTTP server span start, longer rate-limit
retention and a regex-list guard. Strelton already had cron check-ins, HTTP
server spans and rate-limit handling, but the surfaces were narrower.

## Decision

Adopt the reference behaviour where it fits the local SDK:

- Add `strelton.crons` and extend `capture_check_in` with `monitor_slug`,
  `monitor_config` and optional check-in ids.
- Add `APSchedulerIntegration` with cron and interval monitor conversion,
  timezone validation, exclusion patterns and executor patching.
- Populate standard HTTP request attributes when WSGI and ASGI server spans
  start.
- Keep the longest rate-limit window across all categories in a header.
- Match exclusion patterns through a helper that tolerates empty and invalid
  regexes.

## Consequences

- Callers can use the reference cron API without changing their monitor
  names or schedules.
- APScheduler jobs get check-ins even when they are added directly to the
  scheduler rather than through `instrument_apscheduler`.
- HTTP server spans carry enough context for latency and error analysis from
  the first moment of the request.
- Malformed rate-limit or exclusion input degrades safely instead of raising.
