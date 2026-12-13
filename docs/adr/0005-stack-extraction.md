# ADR-0005 — Stack Extraction and Exception Chains

Status: accepted
Date: 2026-12-13

## Context

PCAP-E06, E08 and E12 require exception cause and context chains with suppress-context awareness, frames with module, function, normalised filename, line and in-app classification, no source text by default, and messages that are truncated and normalised for grouping.

## Decision

- The implementation lives in `strelton.stack` and exposes `capture_exception`, `normalize_message`, `DEFAULT_MAX_FRAMES` and `DEFAULT_MAX_CHAIN`.
- Frames come from `traceback.walk_tb` plus code objects. The implementation never calls `traceback.extract_tb` or `linecache`, so source lines are not read.
- In-app means the absolute path is under a configured root (default: current working directory), is not under the SDK package, and is not under `purelib`, `platlib` or `stdlib`.
- In-app filenames are relative POSIX paths. External filenames are reduced to their basename to avoid leaking home directories.
- Messages pass through `safe_value.sanitize`, then UUIDs, `0x` addresses, long hex tokens and whitespace are normalised. The result is truncated to the policy string limit.
- Chains follow `__cause__` first, then `__context__` unless `__suppress_context__` is set. `max_chain` limits depth and sets `chain_truncated` on the parent when the next link is omitted.
- `max_frames` limits frames and sets `frames_truncated`.

## Consequences and limits

- In-app classification is heuristic. Editable installs, vendored code under the working directory or unusual layouts can be misclassified; callers can pass explicit roots.
- Source text is absent by design. Source context is an opt-in later item (P-053).
- Message normalisation helps grouping; full value-pattern redaction is P-014.
