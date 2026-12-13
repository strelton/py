# ADR-0018 — In-Package Ed25519 Verification and Key Bundle Loading

Status: accepted
Date: 2026-12-13

## Context

Workbook P-024 and DEC-P5 require signature verification without a dependency. Remote configuration and key bundles are infrequent, cached data, so a small pure-Python verifier is acceptable. The standard library has no Ed25519 implementation. `cryptography` may be used only as an optional accelerator, and it is not installed in this workspace.

The workbook refers to ADR 0012 for this decision. ADR 0012 in this repository already covers the WSGI and ASGI wrappers, so this record continues the local sequence.

## Decision

- `strelton/_remote/ed25519.py` implements RFC 8032 Ed25519 verification over the twisted Edwards curve with extended coordinates. It supports only verification; it has no signing path and never handles a private key.
- Point decoding is canonical: the encoding is 32 bytes, the y coordinate is below the field prime, the recovered x coordinate is on the curve, the x sign is honoured and negative zero is rejected.
- Verification rejects a scalar `S` at or above the group order `L`, hashes `R || A || message` with SHA-512, and checks `[S]B = R + [k]A` in projective coordinates.
- Inputs may be bytes, hexadecimal text or base64 text. `verify()` returns `False` for malformed inputs and never raises.
- The implementation is cofactorless and does not multiply by the cofactor or reject small-order public keys separately. It follows the RFC equation; strict small-order rejection can be added without changing the API.
- `strelton/_remote/key_bundle.py` loads a JSON key bundle whose exact bytes are signed by a caller-supplied root key. The signature is detached; the loader verifies it before parsing JSON.
- The bundle schema is local and minimal: a positive integer `version`, a bounded non-empty `keys` list, and records with `kid`, `public_key`, optional `not_before`, optional `not_after` and an optional `status` of `active`, `retired` or `revoked`.
- The loader rejects oversized documents, malformed JSON, duplicate key ids, unknown fields, invalid public keys, invalid timestamps, empty validity windows and unknown statuses. Key ids and public keys are bounded and decoded strictly.
- `KeyRecord.usable()` accepts `active` and `retired` keys inside their validity window. `KeyBundle.active_keys()` returns only active keys. `KeyBundle.verify()` refuses revoked, expired, not-yet-valid and unknown keys.
- Documents are capped at 64 KiB, bundles at 64 keys and key ids at 128 characters. These caps are denial-of-service bounds for infrequent signed data.
- The trust anchor is supplied by the caller. The SDK does not fetch it, discover it or accept it from the document it verifies.

## Measurements

On CPython 3.13.15, one verification of RFC 8032 test vector 1 averaged **3.79 ms** over 20 runs. The full vector and bundle drill completes in about **178 ms**. No runtime dependency is added.

## Consequences and limits

- Verification is not constant time. It processes public keys, signatures and messages, not secrets; timing exposure is limited to public verification inputs.
- The local bundle schema is provisional until the cloud publishes the key bundle envelope, signature domain separation, root trust anchor distribution and rotation/revocation feed. The loader does not invent wire fields beyond the local schema.
- There is no cache, no background refresh and no automatic rotation. The remote configuration client in P-058 owns caching, version monotonicity, expiry and kill-switch behavior.
- Revocation is enforced only from the loaded bundle. A revoked key already cached elsewhere must be removed by the remote configuration client when a newer bundle arrives.
- The verifier does not provide signing, key generation or private-key storage. Tests use RFC 8032 seeds in the drill only.
