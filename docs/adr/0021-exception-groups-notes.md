# ADR-0021 — ExceptionGroup Trees and Notes

Status: accepted
Date: 2026-12-13

## Context

Workbook P-041 and PCAP-E07 require `ExceptionGroup` and `BaseExceptionGroup` trees, `__notes__`, and `except*` behavior. Python 3.11 introduced these types; the package supports Python 3.9, so the implementation must feature-detect them without importing a missing name.

The shared cloud schema for exception groups is requested in CR-PY-02 and is not yet published. DEC-P1 requires Python-specific facts to travel in existing extensible fields.

## Decision

- `strelton.stack.capture_exception` adds bounded `exceptions` arrays to a snapshot when the exception is a `BaseExceptionGroup`.
- Each child is a normal snapshot with its own type, message, frames, notes, cause/context chain and nested `exceptions`.
- `__notes__` are copied only when they are strings. Non-string entries are skipped without calling `repr`.
- Notes are normalised and capped at 16 entries and 512 characters each. Extra entries set `notes_truncated`.
- Group breadth is capped at 10 children per group and 24 children in total per capture. Extra children set `exceptions_truncated`.
- Traversal depth shares `max_chain` (default 8). A depth cut sets `chain_truncated`.
- An active-path identity set prevents cycles. A revisited exception gets `cycle: true` and no children.
- Group messages come from the safe `message` attribute. Group types are named `ExceptionGroup`, `BaseExceptionGroup` or their qualified subclass name.
- `except*` groups are ordinary groups. The drill builds one through compiled source on Python 3.11+ and checks that the wrapped subgroup remains a group with a `ValueError` child.
- Redaction runs later over the whole event, so notes and child messages pass the same always-on redaction as top-level messages.

The `exceptions` and `notes` keys are provisional Python extensions until CR-PY-02 publishes the cloud shape.

## Consequences and limits

- Deep or wide groups are intentionally truncated. The caps bound event size and traversal time.
- The default group caps are 10 children per group and 24 total; callers may raise them through `capture_exception` arguments.
- `ErrorFilter.prune_groups` classifies each group child recursively. Dropped children are removed; a group whose children are all dropped is dropped as a whole. Cause and context chains are not pruned.
- Python 3.9 and 3.10 produce ordinary snapshots; the group code path is dormant because the built-in type does not exist.
- The local fingerprint uses the group's type, message and frames. Shared grouping vectors remain pending P-016.
