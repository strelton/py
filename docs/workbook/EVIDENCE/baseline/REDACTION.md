# Baseline — Redaction Engine (P-014)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit redaction
PASS redaction (720.2 ms)
```

Direct probe output:

```
{"aadhaar": true, "adversarial": true, "allowlist": true, "aws": true,
 "build": true, "card": true, "custom_pattern": true, "entropy": true,
 "entropy_off": true, "facade": true, "github": true, "iban": true,
 "idempotent": true, "ifsc": true, "ip": true, "ip_keep": true,
 "ip_remove": true, "ip_truncated": true, "jwt": true, "key_rule": true,
 "marker": true, "oversized": true, "pan": true, "password": true,
 "phone": true, "private": true, "safe": true, "ssn": true,
 "stats": true, "unsafe_pattern": true, "upi": true, "url": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 42 files, 0 problems
All checks passed!
Success: no issues found in 15 source files
```

## Covered

- GitHub, AWS, JWT, private-key block, bearer-token and URL-userinfo canaries are absent from the redacted event.
- Card, SSN, PAN, Aadhaar, IBAN, IFSC, UPI, phone and IPv4 canaries are absent; a git-style hex build id is preserved.
- Denied keys replace their values with `[Filtered]`; an allowed key keeps its value while a denied sibling is still filtered.
- Entropy detection removes an unseen base64-like token and can be disabled without disabling key or pattern rules.
- Custom patterns are applied; unsafe patterns are skipped by the validation rule.
- Redaction is idempotent on the full probe payload.
- Oversized fields are truncated with a counted drop; a 100 KB adversarial string finishes under the drill's one-second ceiling.
- IPv4 modes `keep`, `truncate` and `remove` behave as configured.
- The public facade redacts a canary message before the handler and the local ingest server receive it.
- Config parses `STRELTON_REDACTION_KEYS_ADD`, `STRELTON_REDACTION_PATTERNS_ADD`, `STRELTON_REDACTION_ENTROPY` and `STRELTON_REDACTION_IP`.

## Limits

- The shared JavaScript redaction vector pack is absent because P-011 is blocked. Exact cross-SDK parity is unverified.
- Low-entropy secrets outside a denied key and outside the pattern table are not detected by design.
- Persisted queue and crash-file redaction, inspector reasons and source-bundle exclusions are later work.
- The adversarial timing is a local ceiling, not a benchmark or a published performance claim.
