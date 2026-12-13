# Baseline — Fingerprint and deterministic sampling (P-016, P-017)

Run 2026-12-13 on CPython 3.13.15.

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit vectors
PASS vectors (86.7 ms)
```

```
{"fingerprint_exception-message": true, "fingerprint_in-app-frames": true,
 "fingerprint_mechanism-differs": true, "fingerprint_normalised-message": true,
 "grouping_normalised-message": true, "grouping_same-exception-groups": true,
 "redaction_denied-key-password": true, "redaction_url-userinfo": true,
 "sampling_full-rate": true, "sampling_half-high-trace": true,
 "sampling_half-low-trace": true, "sampling_quarter-high": true,
 "sampling_quarter-low": true, "sampling_zero-rate": true,
 "source": true, "version": true}
```

## Covered

- Event type, normalised message, mechanism and top in-app frames feed the
  fingerprint.
- UUIDs, addresses, long hex strings and whitespace collapse through
  `normalize_message`.
- Mechanism changes split groups; in-app frames are selected ahead of library
  frames.
- Deterministic sampling matches boundary vectors at rates 0, 0.25, 0.5 and 1.

## Limits

- The vector pack is local; cross-SDK comparison is recorded separately.
