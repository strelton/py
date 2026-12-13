# Trusted Publishing and PyPI Name Reservation

Status: prepared, not executed. No tag, publish or release command has been run (R-11).

## PyPI names to reserve (Q-P1)

Primary distributions:

| Name | Purpose |
|---|---|
| `strelton` | core pure-Python wheel |
| `strelton-cli` | CLI and wizard |
| `strelton-local` | local development server |
| `strelton-speedups` | optional compiled accelerators |
| `strelton-importers` | migration helpers |

Defensive placeholders (recommended): `strelton-py`, `strelton-sdk`, `strelton-python`, `strelt0n`, `streltonn`, `strelto`, `stre1ton`.

Owner actions (cannot be done from the sandbox):

1. Create or confirm a PyPI organization account with 2FA.
2. Reserve each name above (publish a placeholder or use PyPI's name reservation flow).
3. Add a Trusted Publisher for each distribution: owner `strelton`, repository `py`, workflow `publish.yml`, environment `pypi`.
4. Do not create long-lived API tokens; OIDC trusted publishing only.
5. Create the `pypi` environment in the GitHub repository.

## Workflow

`.github/workflows/publish.yml` is manual-only (`workflow_dispatch`). It builds `packages/strelton` and publishes with `pypa/gh-action-pypi-publish` using OIDC (`id-token: write`). It is not triggered by tags or pushes.

## Local release dry run (no publish)

```
bash tools/release_dry_run.sh
```

This builds the wheel with `uv build` and inspects its contents with `tools/wheel_audit.py`:

- `strelton/py.typed` must be present.
- No `test`, `spec` or `mock` name tokens.
- No `.pth` files (no install-time code).
- No secret patterns in packaged text files.

The dry run does not upload anything. Publishing stays behind the owner's release gate.
