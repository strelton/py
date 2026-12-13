# ADR-0004 — Safe Value Handling

Status: accepted
Date: 2026-12-13

## Context

Workbook 9.1: the SDK must never call `repr`, `str`, `format` or iterate `__dict__` on objects whose type is not known to be safe. Those calls can run application code, hit databases, block on I/O, recurse, raise or leak secrets. Containers need depth, breadth, total-size and cycle limits.

## Decision

- The implementation lives in `strelton.safe_value` and exposes `SafeValuePolicy`, `DEFAULT_POLICY`, `sanitize` and `register_representer`.
- Dispatch is on `type(value)` with exact checks for scalars; `issubclass` is used only for built-in bases and wrapped so it cannot raise out of the sanitizer.
- Safe scalars pass through. Strings are truncated. Bytes and bytearray are summarised by length. `datetime`, `date`, `time`, `timedelta`, `Decimal`, `UUID` and `Enum` are normalised through their base-class methods.
- Containers are walked with depth, per-container breadth, total-node and identity-cycle limits. Built-in base methods (`dict.items`, `list.__iter__`, and so on) bypass subclass overrides.
- Unknown objects are described by qualified type name plus a length when the type is a built-in container subclass.
- Exceptions are reduced to type name and a message built only from sanitised plain arguments. A subclass `__str__` is never called.
- Representers are registered explicitly. Exceptions are isolated and elapsed time is measured; a call over 50 ms is marked `budget`.
- Dictionary keys are sanitised. A case-insensitive denylist keeps the key and replaces its value with `[Filtered]`.

## Consequences and limits

- The representer budget is measured after the call, not preemptive. A blocking representer can still block; policy and a future thread isolation step must address it.
- `issubclass` can execute metaclass hooks for hostile metaclasses. Those calls are guarded and fall back to an `unavailable` marker.
- The redaction engine (P-014) layers value patterns and validators on top of this module.
