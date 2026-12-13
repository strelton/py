# ADR-0002 — Repository Layout

Status: accepted
Date: 2026-12-13

## Context

Workbook DEC-P10 requires a monorepo with the distributions as subdirectories, a modern build backend and a fast environment tool. The project is at Wave PW0 with no runtime code yet.

## Decision

- The repository root is a uv workspace: `[tool.uv.workspace] members = ["packages/*"]`, with `[tool.uv] package = false` and shared ruff/mypy configuration.
- The core distribution lives at `packages/strelton/` with the package root at `packages/strelton/` (flat layout since ADR 0077).
- Companion distributions (`strelton-cli`, `strelton-local`, `strelton-speedups`, `strelton-importers`) will be added as `packages/<name>/` in their own waves. They are not created now to avoid presenting empty no-ops (R-9).
- Tooling lives in `tools/`, ledgers in `docs/workbook/`, ADRs in `docs/adr/`.

## Consequences

- `uv sync` at the root manages all workspace members.
- The core wheel builds from `packages/strelton` with hatchling and ships `py.typed`.
- Adding a distribution means adding a directory under `packages/` that the member glob already matches.
- The root is not a package, so it cannot be published by accident.
