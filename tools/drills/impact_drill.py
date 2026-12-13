import json

from strelton.impact import ImpactError, ImpactHasher


def main() -> int:
    checks: dict[str, bool] = {}
    salt = "tenant-secret-salt-32-bytes-long"
    hasher = ImpactHasher(salt)
    user = hasher.user("user-123")
    checks["deterministic"] = user == hasher.user("user-123")
    checks["salt"] = user != ImpactHasher(salt + "-other").user("user-123")
    checks["namespace"] = (
        hasher.user("same") != hasher.tenant("same")
        and hasher.tenant("same") != hasher.session("same")
    )
    checks["unicode"] = hasher.user("café") == hasher.user("café")
    checks["bytes"] = hasher.user(b"user-123") == hasher.user("user-123")
    checks["number"] = hasher.tenant(42) == hasher.tenant("42")
    checks["length"] = (
        len(user) == 32
        and len(ImpactHasher(salt, length=16).user("x")) == 16
        and len(ImpactHasher(salt, length=64).user("x")) == 64
    )
    context = hasher.context(
        user_id="user-123",
        tenant_id="tenant-9",
        session_id="session-7",
    )
    checks["context"] = (
        context.user_hash == user
        and context.tenant_hash == hasher.tenant("tenant-9")
        and context.session_hash == hasher.session("session-7")
        and set(context.as_dict()) == {"user_hash", "tenant_hash", "session_hash"}
    )
    checks["repr"] = (
        "user-123" not in repr(context)
        and "tenant-9" not in repr(context)
        and "session-7" not in repr(context)
    )
    checks["empty_context"] = hasher.context().as_dict() == {}
    checks["invalid"] = all(
        (
            _raises(lambda: ImpactHasher("short")),
            _raises(lambda: ImpactHasher(salt, length=15)),
            _raises(lambda: ImpactHasher(salt, length=65)),
            _raises(lambda: hasher.user("")),
            _raises(lambda: hasher.user(b"")),
            _raises(lambda: hasher.user(True)),
            _raises(lambda: hasher.user(None)),
            _raises(lambda: hasher.hash_value("account", "x")),
        )
    )
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _raises(function) -> bool:
    try:
        function()
    except ImpactError:
        return True
    return False


if __name__ == "__main__":
    raise SystemExit(main())
