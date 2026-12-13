# ADR-0016 — Always-On Redaction Engine

Status: accepted
Date: 2026-12-13

## Context

Workbook P-014 requires a redaction engine with a shared rule table, validators, regional patterns and an entropy rule (section 9.5). Redaction is a mandatory stage in the event pipeline and cannot be disabled (R-2). It runs before sampling, serialisation, queueing and transport.

The shared JavaScript vector pack is not available in this repository (P-011 is blocked). The engine therefore has a local vector drill and records exact cross-SDK parity as unverified.

## Decision

- `strelton/redaction.py` owns `RedactionPolicy`, `Redactor`, `redact` and `redact_with_stats`.
- The engine applies rules in this order: key rules, value pattern rules with validators, entropy rules, structural rules and size caps.
- Key rules use a normalized denylist. A denied key's value is replaced with `[Filtered]`. `allow_keys` bypasses the key rule, but value patterns still run on the value.
- Value patterns cover private-key blocks, JWTs, bearer and basic credentials, GitHub, AWS, Slack, Stripe and Google tokens, key-value assignments and URL userinfo.
- Validators cover Luhn card numbers, US SSNs, Indian PAN and Aadhaar (Verhoeff), IFSC, UPI handles, IBAN (mod-97) and phone numbers. Aadhaar and card rules use alphanumeric boundaries so hex build ids are not partially redacted.
- The entropy rule scans base64-like tokens, requires mixed character classes and spares git-style hex build ids, UUIDs and version strings. It is enabled by default and can be disabled only as a detection rule, not as a whole-engine switch.
- Structural rules cap depth, item count, input scan size and output string size. Oversized fields are truncated or replaced, counted in `truncated`, and the event is never dropped.
- Each redaction pass has a 50 ms budget. If the budget expires, remaining strings fail closed to `[Filtered]` and the deadline is counted.
- IPv4 and IPv6 values are truncated by default. `keep`, `truncate` and `remove` are supported.
- Additional keys and patterns come from `Config.redaction_keys_add`, `Config.redaction_patterns_add`, `Config.redaction_entropy` and `Config.redaction_ip`. Custom patterns are length-limited and rejected when they contain obvious nested-quantifier, backreference or quantified-alternation risks.
- `_facade._deliver` redacts the enriched event after scope enrichment and before the handler or transport sees it. If redaction cannot produce a dictionary, delivery fails closed with a redaction-error event instead of sending the original.
- The public facade exposes `RedactionPolicy`, `Redactor` and `redact` lazily. The redaction module is not imported by a bare `import strelton`.

## Consequences and limits

- Exact output parity with the JavaScript shared vector pack is unverified until P-011 unblocks. The local drill is the current evidence.
- Arbitrary low-entropy secrets are only caught when they sit under a denied key or match a configured pattern. This is intentional: guessing every short string would destroy useful context.
- Redaction covers event delivery. Persisted queues, crash files and source bundles still need their own storage and permission rules in later waves.
- The inspector does not yet explain every redaction decision field by field. Reasons and diffs belong to the inspector work in PW2.
- Custom pattern validation reduces obvious catastrophic-backtracking risk, but it is not a formal ReDoS proof. The scan cap and deadline bound the damage.
- No performance claim is made for the engine beyond the drill's adversarial ceiling. Redaction throughput is measured in the performance wave.
