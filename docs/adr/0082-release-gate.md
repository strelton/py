# 0082 — Release gate, provenance and size table

## Context

PW10 requires aligned versions, a generated changelog, verified provenance and
attestations, a compatibility matrix and size table, and tags created locally
before stopping at the release gate. Earlier releases were verified with ad hoc
commands, so a release could miss a version source or package-root metadata.

## Decision

`tools/release_gate.py` reads the version from `strelton.__version__`,
`packages/strelton/pyproject.toml`, `uv.lock`, the drill-kit and
`CHANGELOG.md`. It requires all five to agree, the working tree to be clean and
the tag to point at HEAD.

The gate inspects the wheel and sdist for `py.typed`, `.pth` files, package-root
metadata, the package `__init__.py` and metadata version. It writes
`docs/release/SIZE.md`, `PROVENANCE.md`, `SBOM.json` and `provenance.json` with
artifact hashes, builder, commit, tag and evidence counts.

## Consequences

- Version drift fails the gate before a tag is pushed.
- Package-root metadata and `.pth` files fail the gate.
- Release size, provenance and SBOM documents are generated, not hand-written.
- The `release-gate` drill covers clean artifacts and common packaging faults.
- The gate stops at the release boundary; it does not push or publish.
