import base64
import hashlib
import json
from typing import Any

from strelton._remote.ed25519 import _BASE, _L, _P, _scalar_mult, verify
from strelton._remote.key_bundle import load_key_bundle

ROOT_SEED = bytes.fromhex(
    "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60"
)
KEY_ONE_SEED = bytes.fromhex(
    "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb"
)
KEY_TWO_SEED = bytes.fromhex(
    "c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7"
)


def main() -> int:
    vectors = [
        (
            "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a",
            "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b",
            b"",
        ),
        (
            "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c",
            "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00",
            bytes.fromhex("72"),
        ),
        (
            "fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025",
            "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac18ff9b538d16f290ae67f760984dc6594a7c15e9716ed28dc027beceea1ec40a",
            bytes.fromhex("af82"),
        ),
    ]
    checks = {
        f"vector_{index + 1}": verify(public_key, signature, message)
        for index, (public_key, signature, message) in enumerate(vectors)
    }
    public_key, signature, message = vectors[0]
    signature_bytes = bytes.fromhex(signature)
    checks["tamper_message"] = not verify(public_key, signature, b"x")
    checks["tamper_signature"] = not verify(
        public_key, signature_bytes[:-1] + bytes([signature_bytes[-1] ^ 1]), message
    )
    checks["tamper_key"] = not verify(vectors[1][0], signature, message)
    checks["s_out_of_range"] = not verify(
        public_key, bytes.fromhex("00" * 32) + _L.to_bytes(32, "little"), message
    )
    checks["malformed"] = not verify("not-a-key", "not-a-signature", message)
    checks["text_message"] = verify(public_key, signature, "")
    checks["base64"] = verify(
        _to_base64(bytes.fromhex(public_key)),
        _to_base64(signature_bytes),
        message,
    )

    root_public = _public(ROOT_SEED)
    key_one_public = _public(KEY_ONE_SEED)
    key_two_public = _public(KEY_TWO_SEED)
    key_one_hex = key_one_public.hex()
    key_two_hex = key_two_public.hex()
    bundle_document = {
        "version": 1,
        "keys": [
            {
                "kid": "key-1",
                "public_key": key_one_hex,
                "not_before": 0,
                "status": "active",
            },
            {
                "kid": "key-2",
                "public_key": key_two_hex,
                "not_before": 0,
                "not_after": 100,
                "status": "active",
            },
            {
                "kid": "key-3",
                "public_key": key_two_hex,
                "not_before": 0,
                "status": "revoked",
            },
            {
                "kid": "key-4",
                "public_key": key_one_hex,
                "not_before": 0,
                "status": "retired",
            },
        ],
    }
    raw, bundle_signature = _signed(bundle_document, ROOT_SEED)
    bundle = load_key_bundle(raw, bundle_signature, root_public, now=50)
    checks["bundle_load"] = (
        bundle.version == 1
        and len(bundle.keys) == 4
        and tuple(record.kid for record in bundle.active_keys(now=50))
        == ("key-1", "key-2")
    )
    key_one_message = b"bundle-key-1"
    _, key_one_signature = _sign(KEY_ONE_SEED, key_one_message)
    checks["bundle_verify"] = bundle.verify(
        "key-1", key_one_signature, key_one_message, now=50
    )
    checks["bundle_retired"] = bundle.verify(
        "key-4", key_one_signature, key_one_message, now=50
    )
    key_two_message = b"bundle-key-2"
    _, key_two_signature = _sign(KEY_TWO_SEED, key_two_message)
    checks["bundle_expired"] = not bundle.verify(
        "key-2", key_two_signature, key_two_message, now=200
    )
    checks["bundle_revoked"] = not bundle.verify(
        "key-3", key_two_signature, key_two_message, now=50
    )
    checks["bundle_unknown"] = not bundle.verify(
        "missing", key_one_signature, key_one_message, now=50
    )
    checks["bundle_key_error"] = _raises(KeyError, lambda: bundle.key("missing"))
    checks["bundle_tampered"] = _raises(
        ValueError, lambda: load_key_bundle(raw + b" ", bundle_signature, root_public)
    )
    checks["bundle_wrong_root"] = _raises(
        ValueError, lambda: load_key_bundle(raw, bundle_signature, key_one_public)
    )
    checks["bundle_bad_signature"] = _raises(
        ValueError, lambda: load_key_bundle(raw, bytes(64), root_public)
    )
    checks["bundle_oversized"] = _raises(
        ValueError,
        lambda: load_key_bundle(b"x" * 65537, bytes(64), root_public),
    )
    checks["bundle_invalid_json"] = _raises(
        ValueError,
        lambda: load_key_bundle(
            b"not-json", _sign(ROOT_SEED, b"not-json")[1], root_public
        ),
    )
    checks["bundle_duplicate"] = _raises(
        ValueError,
        lambda: _load_signed(
            _document_with(bundle_document, [bundle_document["keys"][0]] * 2),
            ROOT_SEED,
            root_public,
        ),
    )
    checks["bundle_bad_status"] = _raises(
        ValueError,
        lambda: _load_signed(
            _document_with(
                bundle_document,
                [dict(bundle_document["keys"][0], status="unknown")],
            ),
            ROOT_SEED,
            root_public,
        ),
    )
    checks["bundle_empty_window"] = _raises(
        ValueError,
        lambda: _load_signed(
            _document_with(
                bundle_document,
                [
                    dict(
                        bundle_document["keys"][0],
                        not_before=10,
                        not_after=10,
                    )
                ],
            ),
            ROOT_SEED,
            root_public,
        ),
    )
    checks["bundle_bad_key"] = _raises(
        ValueError,
        lambda: _load_signed(
            _document_with(
                bundle_document,
                [dict(bundle_document["keys"][0], public_key="00")],
            ),
            ROOT_SEED,
            root_public,
        ),
    )
    checks["bundle_unknown_field"] = _raises(
        ValueError,
        lambda: _load_signed(
            _document_with(
                bundle_document,
                [dict(bundle_document["keys"][0], extra=True)],
            ),
            ROOT_SEED,
            root_public,
        ),
    )
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _sign(seed: bytes, message: bytes) -> tuple[bytes, bytes]:
    digest = hashlib.sha512(seed).digest()
    scalar = int.from_bytes(digest[:32], "little")
    scalar &= (1 << 254) - 8
    scalar |= 1 << 254
    public_key = _encode_point(_scalar_mult(_BASE, scalar))
    nonce = int.from_bytes(
        hashlib.sha512(digest[32:] + message).digest(), "little"
    ) % _L
    r_point = _encode_point(_scalar_mult(_BASE, nonce))
    challenge = int.from_bytes(
        hashlib.sha512(r_point + public_key + message).digest(), "little"
    ) % _L
    s = (nonce + challenge * scalar) % _L
    return public_key, r_point + s.to_bytes(32, "little")


def _public(seed: bytes) -> bytes:
    return _sign(seed, b"")[0]


def _encode_point(point: tuple[int, int, int, int]) -> bytes:
    x, y, z, _ = point
    inverse = pow(z, _P - 2, _P)
    x = x * inverse % _P
    y = y * inverse % _P
    return (y | ((x & 1) << 255)).to_bytes(32, "little")


def _signed(document: Any, seed: bytes) -> tuple[bytes, bytes]:
    raw = json.dumps(document, separators=(",", ":"), sort_keys=True).encode()
    return raw, _sign(seed, raw)[1]


def _load_signed(document: Any, seed: bytes, root_public: bytes) -> Any:
    raw = json.dumps(document, separators=(",", ":"), sort_keys=True).encode()
    return load_key_bundle(raw, _sign(seed, raw)[1], root_public)


def _document_with(document: Any, keys: Any) -> dict[str, Any]:
    return {"version": document["version"], "keys": keys}


def _to_base64(value: bytes) -> str:
    return base64.b64encode(value).decode("ascii")


def _raises(expected: type[BaseException], func: Any) -> bool:
    try:
        func()
    except expected:
        return True
    except Exception:
        return False
    return False


if __name__ == "__main__":
    raise SystemExit(main())
