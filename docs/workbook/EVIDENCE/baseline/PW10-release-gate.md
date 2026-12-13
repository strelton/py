# PW10 release gate evidence

Date: 2026-12-13

`tools/release_gate.py` reads the version from `strelton.__version__`,
`packages/strelton/pyproject.toml`, `uv.lock`, the drill-kit and
`CHANGELOG.md`. It requires all five to agree, the working tree to be clean and
the tag to point at HEAD.

The gate inspects the wheel and sdist for `py.typed`, `.pth` files, package-root
metadata, the package `__init__.py` and metadata version. It writes
`docs/release/SIZE.md`, `PROVENANCE.md`, `SBOM.json` and `provenance.json` with
artifact hashes, builder, commit, tag and evidence counts.

The `release-gate` drill builds synthetic wheel and sdist artifacts, checks a
clean pass and detects missing `py.typed`, wrong metadata versions and `.pth`
files. The gate itself stops at the release boundary and does not push or
publish.

Version: `strelton.__version__`, `packages/strelton/pyproject.toml`, `uv.lock`
and the hello drill report `0.5.5`.
