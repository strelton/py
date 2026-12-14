# Release attestations

Status: the development GPG key signs the attestation, and Sigstore keyless
signing signs the release checksums through the GitHub Actions OIDC identity.
The owner must add the organisation key before public distribution.

## Development key

```
Fingerprint: E8A202F7FA3E7615AEB62F32D4B12678764459F4
UID: Strelton Release (development) <release@strelton.dev>
```

The private key lives only in the build host's GPG keyring. It is not in the
repository, the release bundles or the release assets. This key proves that the
attestation was not modified after signing; it does not prove an organisation
identity.

## Sign

```
python3 tools/sign_release.py --key E8A202F7FA3E7615AEB62F32D4B12678764459F4
```

The command writes:

- `dist/attestation.json` — canonical artifact names, sizes and SHA-256 values,
  plus the tag, commit, signer fingerprint and timestamp;
- `dist/attestation.json.asc` — detached armored signature;
- `dist/strelton-release.asc` — public key.

## Verify

```
gpg --import dist/strelton-release.asc
python3 tools/sign_release.py --verify
```

The verify step checks the GPG signature and recomputes the size and SHA-256
of every artifact named in the attestation. A signed but modified artifact
fails verification.

## Sigstore keyless signature

Workflow `.github/workflows/sign-release.yml` downloads the release
`SHA256SUMS`, signs it with Sigstore keyless signing and verifies the result
inside the same job. The bundle is the release asset
`SHA256SUMS.sigstore.json`. The release asset is the evidence; it is not
duplicated in the repository.

```
cosign verify-blob \
  --bundle SHA256SUMS.sigstore.json \
  --certificate-identity \
    "https://github.com/strelton/py/.github/workflows/sign-release.yml@refs/heads/pw7-endpoint-cost" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  SHA256SUMS
```

The identity is the repository workflow, not an organisation. The signature
proves that the checksum file was produced by that workflow in this repository.

## Owner action

Before public distribution, replace the development key with the organisation
release key, re-run `tools/sign_release.py`, and publish the new fingerprint in the
release notes. Do not upload the private key.
