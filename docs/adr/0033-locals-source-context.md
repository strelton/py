# ADR-0033 — Opt-In Locals, Source Context and Source Bundles

Status: accepted
Date: 2026-12-13

## Context

Workbook P-053, PCAP-E10/E11 and DEC-P8 require local variables and source context to be off by default, allowlisted when enabled, redacted and size-limited, and source bundles to be produced through the CLI. Unknown objects must never be passed to `repr`.

## Decision

- `LocalsPolicy` is disabled by default and has no allowlist. `capture_locals` returns an empty mapping unless the policy is enabled and names are allowlisted.
- Only allowlisted names that exist in the frame are captured. Values pass `safe_value.sanitize` with depth, item, total and string caps, then the redaction pipeline.
- Frames from `site-packages`, `dist-packages` and the standard library never contribute locals.
- Unknown objects are described by type and length through the safe value rules; the SDK never calls `repr` on them.
- `SourceContextPolicy` is disabled by default. When enabled, `capture_source_context` reads a bounded window around the current line, caps the line count and line length, and redacts each line.
- `capture_frame_context` combines the two policies and omits disabled sections.
- `create_source_bundle` writes a ZIP of Python files with deterministic relative names, skips caches, virtual environments, hidden paths and symlinks, and applies file, size and total caps. The bundle is mode `0600`; a directory created for it is mode `0700`.
- `strelton sourcebundle --path ... --output ...` creates a bundle. `--upload` posts it to `/source-bundles` with a bearer token from `STRELTON_API_TOKEN`; a missing token or URL is a CLI error.

## Consequences and limits

- Enabling locals or runtime source context increases privacy exposure. The default is no collection.
- Source bundles may contain secrets present in source files. They are explicit opt-in artifacts and must be treated as tenant-secret data.
- The upload path is implemented but was not exercised against a real endpoint in the sandbox; only the missing-token guard is drilled.
- Redaction is best-effort and does not replace keeping secrets out of source code.
