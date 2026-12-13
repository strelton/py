# ADR-0084 — Version 1.0 release

Status: accepted
Date: 2026-12-13

## Context

The SDK completed PW0 to PW10, shipped 0.5.6, and passed conformance, Ruff,
mypy, 111 drills, the release gate and a six-interpreter import matrix. The
remaining workbook activities were reporting, packaging and release
presentation rather than missing capability.

## Decision

- Release `1.0.0` from the existing `pw7-endpoint-cost` line.
- Treat the documented public API in `strelton.__all__`, the CLI and the
  `strelton-run` launcher as stable for the 1.x line. The cloud wire contract
  remains provisional where the workbook marks it so.
- Publish a user README at the repository root and in the package so the wheel,
  sdist and repository describe the shipped surface rather than the PW0
  skeleton.
- Fix `strelton-run` to return the target exit code and stay quiet on stdout.
  The launcher had delegated to the CLI, which collapsed the target code to
  0 or 1 and printed the CLI result.
- Add `tools/pack_release.py` to assemble a release bundle containing the
  README, changelog, licence, workbook, ADRs, release evidence, compatibility
  matrix, wheel, sdist, `RELEASE.json` and `SHA256SUMS`.
- Keep the full per-run drill evidence available as an optional full bundle.
  The default bundle carries baseline, comparison and scorecard evidence so the
  release stays reviewable without shipping 14,000 transient files.

## Consequences

- `1.0.0` is the first stable line. Breaking changes require a major version.
- The launcher now preserves the target exit code, including `SystemExit(7)`,
  and writes no result text to stdout.
- Release bundles are reproducible from `tools/pack_release.py` and the gate
  metadata in `docs/release/`.
- Seven-day soak runs, external threat and privacy review, and signed artifact
  attestations remain owner-run activities. They are recorded in the final
  report rather than claimed as completed by this ADR.
