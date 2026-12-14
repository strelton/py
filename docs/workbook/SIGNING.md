# Release attestations

Status: tooling complete; the development key below signed the local release.
The owner must replace it with the organisation key before public distribution.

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

## Owner action

Before public distribution, replace the development key with the organisation
release key, re-run `tools/sign_release.py`, and publish the new fingerprint in the
release notes. Do not upload the private key.
