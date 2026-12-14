# 0093 — Sigstore keyless release signature

Status: accepted
Date: 2026-12-14

## Context

The development GPG key proves integrity but not an organisation identity. A
public release should carry a signature that a consumer can verify against a
public trust root without importing a private project key.

## Decision

`.github/workflows/sign-release.yml` signs the release `SHA256SUMS` with
Sigstore keyless signing through the GitHub Actions OIDC identity. The bundle
is uploaded as the release asset `SHA256SUMS.sigstore.json`.

Verification pins both the workflow identity and the OIDC issuer:

```
cosign verify-blob \
  --bundle SHA256SUMS.sigstore.json \
  --certificate-identity \
    "https://github.com/strelton/py/.github/workflows/sign-release.yml@refs/heads/pw7-endpoint-cost" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  SHA256SUMS
```

## Consequences

- A consumer can verify the checksum file against GitHub's OIDC issuer and the
  repository workflow identity.
- The GPG attestation remains useful for offline integrity checks.
- The organisation release key is still the owner's long-term signing identity.
