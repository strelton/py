import json

from strelton.feature_flags import (
    FeatureContext,
    FeatureFlag,
    FeatureFlagClient,
    FeatureFlagError,
)


def main() -> int:
    checks: dict[str, bool] = {}
    flags = [
        FeatureFlag("new-ui", {"off": False, "on": True}, "off"),
        FeatureFlag("disabled", {"off": False, "on": True}, "off", enabled=False),
        FeatureFlag("half", {"off": False, "on": True}, "off", rollout=0.5),
        FeatureFlag("label", {"a": "alpha", "b": "beta"}, "a"),
    ]
    client = FeatureFlagClient(flags)
    context = FeatureContext(user_hash="user-a")
    first = client.evaluate("new-ui", context)
    checks["deterministic"] = first == client.evaluate("new-ui", context)
    checks["targeted"] = (
        first.reason == "targeted"
        and first.variant in {"off", "on"}
        and first.value == (first.variant == "on")
    )
    checks["disabled"] = (
        client.evaluate("disabled", context).reason == "disabled"
        and client.evaluate("disabled", context).value is False
    )
    checks["missing"] = (
        client.evaluate("missing", context, 42).value == 42
        and client.evaluate("missing", context, 42).reason == "missing"
    )
    checks["no_context"] = (
        client.evaluate("new-ui").reason == "no-context"
        and client.evaluate("new-ui").value is False
    )
    checks["rollout_zero"] = (
        FeatureFlagClient(
            [FeatureFlag("zero", {"off": False, "on": True}, "off", rollout=0.0)]
        )
        .evaluate("zero", context)
        .reason
        == "rollout"
    )
    variants = {
        client.evaluate("half", FeatureContext(user_hash=f"user-{index}")).variant
        for index in range(100)
    }
    checks["rollout_split"] = variants == {"off", "on"}
    checks["helpers"] = (
        client.boolean("new-ui", context) == first.value
        and client.string("label", context) in {"alpha", "beta"}
        and client.object("label", context) in {"alpha", "beta"}
    )
    mapped = client.resolve_boolean_value(
        "new-ui",
        True,
        {"user_hash": "user-a"},
    )
    checks["openfeature"] = (
        mapped == first.value
        and client.resolve_string_value("label", "x", context) in {"alpha", "beta"}
        and client.resolve_object_value("label", None, context) in {"alpha", "beta"}
        and client.get_metadata() == {"name": "strelton-feature-flags"}
    )
    checks["targeting_key"] = (
        FeatureContext(attributes={"targeting_key": "tenant-a"}).identity()
        == "tenant-a"
    )
    checks["context_dict"] = (
        FeatureContext(user_hash="u", attributes={"plan": "pro"}).as_dict()
        == {"user_hash": "u", "attributes": {"plan": "pro"}}
    )
    checks["invalid"] = all(
        (
            _raises(lambda: FeatureFlag("", {"off": False}, "off")),
            _raises(lambda: FeatureFlag("x", {}, "off")),
            _raises(lambda: FeatureFlag("x", {"off": False}, "missing")),
            _raises(lambda: FeatureFlag("x", {"off": False}, "off", rollout=2)),
            _raises(lambda: client.evaluate("new-ui", object())),
        )
    )
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _raises(function) -> bool:
    try:
        function()
    except (FeatureFlagError, AttributeError):
        return True
    return False


if __name__ == "__main__":
    raise SystemExit(main())
