# Baseline — ExceptionGroup Trees and Notes (P-041)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit exception-groups
PASS exception-groups (59.6 ms)
```

Probe output:

```
{"base_group": true, "cause_chain": true, "child_frames": true,
 "child_message": true, "child_notes": true, "child_type": true,
 "children_bound": true, "cycle": true, "depth_bound": true,
 "except_star": true, "group_children": true, "group_message": true,
 "group_notes": true, "group_type": true, "nested": true,
 "non_string_note_skipped": true, "notes_bound": true,
 "notes_redacted": true, "prune_all_children": true,
 "prune_control_flow": true, "prune_ignored": true,
 "prune_nested": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 56 files, 0 problems
All checks passed!
Success: no issues found in 24 source files
```

## Covered

- `ExceptionGroup` and `BaseExceptionGroup` roots with type and message.
- Nested groups preserve tree shape and child types.
- Notes on groups and children, bounded at 16 and flagged when truncated.
- Child breadth bounded at 10 per group, flagged when truncated.
- Depth bounded by `max_chain`, flagged with `chain_truncated`.
- A cyclic group subclass is stopped with `cycle: true`.
- Non-string notes are skipped without repr.
- `except*` wraps a selected subgroup and the snapshot preserves it.
- Cause chains still work on ordinary exceptions.
- A secret canary in a note is absent after `strelton.redact`.
- `ErrorFilter.prune_groups` removes a `KeyboardInterrupt` child and keeps a `ValueError` child.
- A group whose only child is control flow, or is ignored by type, is dropped.
- Nested groups are pruned recursively.

## Limits

- `exceptions` and `notes` are provisional until the cloud schema is published.
- Ignore and control-flow policy prunes group children; cause and context chains are still classified only at the root.
