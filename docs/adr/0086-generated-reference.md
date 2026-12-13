# 0086 — Generated configuration, API and integration reference

Status: accepted
Date: 2026-12-13

## Context

Workbook appendix 12.1 defines a configuration catalog, 12.2 a public API
reference and 12.3 an integration index. The no-docstring rule means those
documents cannot be maintained from inline documentation. Hand-written tables
would drift from the dataclass fields, the public exports and the optional
integration modules.

## Decision

`tools/gen_reference.py` generates three documents under `docs/reference/`:

- `CONFIG.md` from `dataclasses.fields(Config)`, with the field type, default,
  environment variable and a short meaning from an explicit table.
- `API.md` from `strelton.__all__` and live `inspect.signature` output.
- `INTEGRATIONS.md` from the `__all__` assignments in
  `strelton/integrations/*.py`.

The `reference` drill runs the generator in check mode and fails when any
document is stale. The generator writes files only with `--write`.

## Consequences

- The reference documents are generated, not hand-edited.
- A changed config field, public export or integration export fails the drill
  until the reference is regenerated.
- The generator uses the standard library and the installed package only.
- Drill counts increase by one and the final report reflects the new drill.
