from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
PAYLOAD = DIST / "attestation.json"
SIGNATURE = DIST / "attestation.json.asc"
PUBLIC_KEY = DIST / "strelton-release.asc"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _git(*args: str) -> str:
    completed = subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, check=False
    )
    return completed.stdout.strip()


def _key_field(key: str, field: str) -> str:
    completed = subprocess.run(
        ["gpg", "--with-colons", "--list-secret-keys", key],
        capture_output=True,
        text=True,
        timeout=30,
    )
    for line in completed.stdout.splitlines():
        parts = line.split(":")
        if parts[0] == field and len(parts) > 9:
            return parts[9]
    return ""


def _version() -> str:
    text = (ROOT / "packages" / "strelton" / "__init__.py").read_text(
        encoding="utf-8"
    )
    match = re.search(r'^__version__ = "([^"]+)"', text, re.M)
    return match.group(1) if match else "0.0.0"


def _artifacts(version: str) -> list[Path]:
    paths = sorted(DIST.glob(f"strelton-{version}*"))
    paths.append(DIST / "SHA256SUMS")
    paths.append(ROOT / "docs" / "release" / "provenance.json")
    paths.append(ROOT / "docs" / "release" / "SBOM.json")
    return [path for path in paths if path.is_file()]


def build(key: str, version: str, tag: str) -> dict[str, Any]:
    fingerprint = _key_field(key, "fpr")
    uid = _key_field(key, "uid")
    artifacts = [
        {
            "name": str(path.relative_to(ROOT)),
            "size": path.stat().st_size,
            "sha256": _sha256(path),
        }
        for path in _artifacts(version)
    ]
    payload = {
        "schema": "strelton-attestation/1",
        "version": version,
        "tag": tag,
        "commit": _git("rev-parse", "HEAD"),
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "signer": {"fingerprint": fingerprint, "uid": uid},
        "artifacts": artifacts,
    }
    PAYLOAD.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return payload


def sign(key: str) -> None:
    subprocess.run(
        [
            "gpg",
            "--batch",
            "--yes",
            "--armor",
            "--detach-sign",
            "--local-user",
            key,
            "--output",
            str(SIGNATURE),
            str(PAYLOAD),
        ],
        check=True,
        timeout=60,
    )
    subprocess.run(
        [
            "gpg",
            "--batch",
            "--yes",
            "--armor",
            "--output",
            str(PUBLIC_KEY),
            "--export",
            key,
        ],
        check=True,
        timeout=60,
    )


def _artifact_problems(payload: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    for item in payload.get("artifacts", []):
        path = ROOT / item["name"]
        if not path.is_file():
            problems.append(f"missing artifact: {item['name']}")
            continue
        if path.stat().st_size != item["size"]:
            problems.append(f"size mismatch: {item['name']}")
            continue
        if _sha256(path) != item["sha256"]:
            problems.append(f"sha256 mismatch: {item['name']}")
    return problems


def verify() -> int:
    completed = subprocess.run(
        ["gpg", "--verify", str(SIGNATURE), str(PAYLOAD)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    print(completed.stderr.strip())
    if completed.returncode != 0:
        return completed.returncode
    payload = json.loads(PAYLOAD.read_text(encoding="utf-8"))
    problems = _artifact_problems(payload)
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="strelton-attest")
    parser.add_argument("--key", default=os.environ.get("STRELTON_GPG_KEY", ""))
    parser.add_argument("--version", default=_version())
    parser.add_argument("--tag", default="")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args(argv)
    if args.verify:
        return verify()
    if not args.key:
        print(
            "set --key or STRELTON_GPG_KEY to the release signing key",
            file=sys.stderr,
        )
        return 2
    tag = args.tag or f"v{args.version}"
    payload = build(args.key, args.version, tag)
    sign(args.key)
    print(
        json.dumps(
            {
                "payload": str(PAYLOAD.relative_to(ROOT)),
                "signature": str(SIGNATURE.relative_to(ROOT)),
                "public_key": str(PUBLIC_KEY.relative_to(ROOT)),
                "artifacts": len(payload["artifacts"]),
                "fingerprint": payload["signer"]["fingerprint"],
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
