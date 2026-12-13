# ADR-0011 — Typed Config, Dry Run and Inspector

Status: accepted
Date: 2026-12-13

## Context

Workbook 4.2 and P-023 require typed configuration, a dry-run switch, a debug logger and a basic inspector. Environment variable names are stable API.

## Decision

- `strelton.config` exposes `Config`, `ConfigError`, `debug_logger` and `inspect`.
- `Config` is a frozen dataclass covering enabled, debug, dry run, sample rate, environment, release, region, service, log level, process model, queue directory, host-agent socket, tunnel, profiling, performance mode, init mode and an optional `Connection`.
- `Config.from_environment` validates booleans, sample rate (0 to 1), log level, process model, performance mode and init mode. Invalid values raise `ConfigError`.
- `debug_logger` sets the level and adds one stderr `StreamHandler` only when debug is on. Otherwise it installs a `NullHandler`.
- `inspect` returns the version, the redacted config and process facts.
- `Transport` gains `mode="dry_run"`: sends are counted, nothing leaves the process.

## Consequences and limits

- Environment names are stable API.
- The config repr includes the redacted `Connection` repr, never the key.
- Dry run is a transport mode. The facade maps `STRELTON_DRY_RUN` to it in P-027.
