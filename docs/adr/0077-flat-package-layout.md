# 0077 — Flat package source under packages

## Context

The distribution lived at `packages/strelton` with package code at
`packages/strelton/src/strelton`. The duplicate `strelton` segment made paths
long and separated the project metadata from the package modules. The owner
asked for package code to live directly under `packages/strelton`.

## Decision

The package root is `packages/strelton`. It contains `__init__.py`,
`__main__.py`, `_facade.py`, `cli.py`, `py.typed` and the domain packages
`core`, `observability`, `runtime`, `integrations`, `ai`, `ops`, `_compat` and
`_remote`. The `src` directory is removed.

Hatchling force-includes each package entry into the wheel under `strelton/`.
The source distribution includes Python and typed marker files, the README and
the project file. Drill and gate commands use `PYTHONPATH=packages:tools` and
`mypy packages/strelton`.

## Consequences

- Imports remain `strelton.<domain>.<module>`.
- The wheel contains `strelton/` at its root and no project metadata inside it.
- Tools, evidence commands and repository memory use the shorter path.
- A future package split can add distributions under `packages/*` without
  moving the core package again.
