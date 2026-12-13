import json
import subprocess
import tempfile
from pathlib import Path

from strelton._remote import KeyBundle, KeyRecord
from strelton.remote_config import (
    RemoteConfigError,
    SignedConfigClient,
)


def main() -> int:
    checks: dict[str, bool] = {}
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        key = root / "key.pem"
        _generate_key(key)
        public_key = _public_key(key)

        def sign(payload: dict) -> str:
            return _sign(key, payload)

        def envelope(payload: dict, signature: str | None = None) -> bytes:
            return json.dumps(
                {
                    "payload": payload,
                    "kid": "k1",
                    "signature": sign(payload)
                    if signature is None
                    else signature,
                },
                sort_keys=True,
            ).encode("utf-8")

        payload = _payload()
        signed = envelope(payload)
        bundle = KeyBundle(1, (KeyRecord("k1", public_key),))
        calls = {"count": 0}

        def fetcher(url):
            calls["count"] += 1
            return signed

        client = SignedConfigClient(
            "https://config.example/config",
            bundle,
            cache_dir=str(root / "cache"),
            fetcher=fetcher,
        )
        config = client.fetch(now=1000)
        checks["fetch"] = (
            config.version == 2
            and config.get("environment") == "prod"
            and config.get("debug") is True
            and config.sampling_rate("errors") == 0.75
            and config.sampling_rate("traces") == 0.5
            and config.sampling_rate("sessions") == 0.0
        )
        checks["sample"] = (
            config.should_sample("0" * 16, "traces") is True
            and config.should_sample("8" * 16, "traces") is False
            and config.should_sample("0" * 16, "errors") is True
        )
        checks["cache_file"] = (
            root / "cache" / "remote-config.json"
        ).is_file()

        cached_calls = calls["count"]
        client.fetch(now=1001)
        checks["memory_cache"] = calls["count"] == cached_calls

        offline = SignedConfigClient(
            "https://config.example/config",
            bundle,
            cache_dir=str(root / "cache"),
            fetcher=lambda url: (_ for _ in ()).throw(RuntimeError("offline")),
        )
        loaded = offline.fetch(now=1002)
        checks["disk_cache"] = loaded.version == 2 and calls["count"] == cached_calls

        checks["expired"] = _raises(
            lambda: SignedConfigClient(
                "https://config.example/config",
                bundle,
                fetcher=lambda url: signed,
            ).fetch(now=2500, force=True)
        )
        checks["bad_signature"] = _raises(
            lambda: SignedConfigClient(
                "https://config.example/config",
                bundle,
                fetcher=lambda url: envelope(payload, "00" * 64),
            ).fetch(now=1000, force=True)
        )
        checks["unknown_setting"] = _raises(
            lambda: SignedConfigClient(
                "https://config.example/config",
                bundle,
                fetcher=lambda url: envelope(
                    _payload(settings={"unknown": True})
                ),
            ).fetch(now=1000, force=True)
        )
        checks["future"] = _raises(
            lambda: SignedConfigClient(
                "https://config.example/config",
                bundle,
                fetcher=lambda url: envelope(
                    _payload(issued_at=2000, expires_at=3000)
                ),
            ).fetch(now=1000, force=True)
        )

        downgrade = SignedConfigClient(
            "https://config.example/config",
            bundle,
            fetcher=lambda url: signed,
        )
        downgrade.fetch(now=1000)
        old_envelope = envelope(_payload(version=1))
        downgrade._fetcher = lambda url: old_envelope
        checks["downgrade"] = _raises(
            lambda: downgrade.fetch(now=1000, force=True)
        )

    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _payload(
    *,
    version: int = 2,
    issued_at: float = 900,
    expires_at: float = 2000,
    settings: dict | None = None,
) -> dict:
    return {
        "version": version,
        "issued_at": issued_at,
        "expires_at": expires_at,
        "settings": settings
        if settings is not None
        else {
            "environment": "prod",
            "debug": True,
            "max_breadcrumbs": 50,
            "sampling": {"errors": 0.75},
        },
        "sampling": {"traces": 0.5},
    }


def _generate_key(path: Path) -> None:
    subprocess.run(
        ["openssl", "genpkey", "-algorithm", "ED25519", "-out", str(path)],
        check=True,
        capture_output=True,
    )


def _public_key(path: Path) -> bytes:
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / "public.der"
        subprocess.run(
            [
                "openssl",
                "pkey",
                "-in",
                str(path),
                "-pubout",
                "-outform",
                "DER",
                "-out",
                str(output),
            ],
            check=True,
            capture_output=True,
        )
        return output.read_bytes()[-32:]


def _sign(path: Path, payload: dict) -> str:
    canonical = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    with tempfile.TemporaryDirectory() as directory:
        message = Path(directory) / "message.json"
        signature = Path(directory) / "signature.bin"
        message.write_bytes(canonical)
        subprocess.run(
            [
                "openssl",
                "pkeyutl",
                "-sign",
                "-inkey",
                str(path),
                "-rawin",
                "-in",
                str(message),
                "-out",
                str(signature),
            ],
            check=True,
            capture_output=True,
        )
        return signature.read_bytes().hex()


def _raises(function) -> bool:
    try:
        function()
    except RemoteConfigError:
        return True
    return False


if __name__ == "__main__":
    raise SystemExit(main())
