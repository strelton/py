import json

from strelton.connection import (
    ConnectionConfigError,
    InvalidKeyError,
    KeyKind,
    MissingConfigurationError,
    UnknownHostError,
    from_environment,
    key_fingerprint,
    parse_connection,
)

KEY = "bra_live_" + "a" * 24


def main() -> int:
    dsn = f"strelton://{KEY}@ingest.strelton.io/demo?environment=staging&region=eu-west"
    connection = parse_connection(dsn)
    public = parse_connection(f"https://bra_pub_{'b' * 24}@ingest.strelton.io/demo")
    checks = {
        "kind": connection.kind is KeyKind.LIVE,
        "origin": connection.origin == "https://ingest.strelton.io",
        "project": connection.project == "demo",
        "environment": connection.environment == "staging",
        "region": connection.region == "eu-west",
        "envelope": connection.envelope_url
        == "https://ingest.strelton.io/api/demo/envelope",
        "public_warning": public.kind is KeyKind.PUBLIC and bool(public.warnings),
        "fingerprint": key_fingerprint(KEY) in repr(connection),
        "no_key_in_repr": KEY not in repr(connection),
        "no_dict": not hasattr(connection, "__dict__"),
        "redacted": "key" not in connection.redacted()
        and connection.redacted()["key_fingerprint"] == key_fingerprint(KEY),
        "unknown_host": _raises(
            UnknownHostError,
            lambda: parse_connection(f"https://{KEY}@evil.example/demo"),
        ),
        "pat": _raises(
            InvalidKeyError,
            lambda: parse_connection(f"https://bra_pat_{'c' * 24}@ingest.strelton.io/demo"),
        ),
        "missing_key": _raises(
            InvalidKeyError,
            lambda: parse_connection("https://ingest.strelton.io/demo"),
        ),
        "missing_project": _raises(
            MissingConfigurationError,
            lambda: parse_connection(f"https://{KEY}@ingest.strelton.io/"),
        ),
        "invalid_scheme": _raises(
            ConnectionConfigError,
            lambda: parse_connection(f"ftp://{KEY}@ingest.strelton.io/demo"),
        ),
        "env_dsn": from_environment(
            {"STRELTON_DSN": dsn, "STRELTON_ENVIRONMENT": "prod"}
        ).environment
        == "prod",
        "env_parts": from_environment(
            {
                "STRELTON_KEY": KEY,
                "STRELTON_ENDPOINT": "https://ingest.strelton.io",
                "STRELTON_PROJECT": "demo",
            }
        ).project
        == "demo",
        "env_allowlist": from_environment(
            {"STRELTON_DSN": f"https://{KEY}@collect.example.internal/demo"},
            allowed_hosts=("collect.example.internal",),
        ).origin
        == "https://collect.example.internal",
        "env_missing": _raises(MissingConfigurationError, lambda: from_environment({})),
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _raises(expected, func) -> bool:
    try:
        func()
    except expected:
        return True
    except Exception:
        return False
    return False


if __name__ == "__main__":
    raise SystemExit(main())
