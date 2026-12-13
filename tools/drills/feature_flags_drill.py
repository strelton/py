import json
import stat
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from strelton.breadcrumbs import clear_breadcrumbs, get_breadcrumbs
from strelton.feature_flags import (
    FeatureContext,
    FeatureFlag,
    FeatureFlagClient,
    FeatureFlagError,
    ProviderFlagAdapter,
    RemoteFlagProvider,
    record_flag_change,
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

    calls: list[tuple[str, dict, Any]] = []

    class Provider:
        def variation(self, key: str, values: dict, default: Any) -> Any:
            calls.append((key, values, default))
            return {"checkout": True}.get(key, default)

    adapter = ProviderFlagAdapter(Provider(), name="launchdarkly")
    checks["provider_adapter"] = (
        adapter.boolean("checkout", context, False) is True
        and adapter.boolean("missing", context, False) is False
        and calls[0][1] == {"user_hash": "user-a"}
        and adapter.get_metadata()["name"] == "strelton-launchdarkly-adapter"
    )
    clear_breadcrumbs()
    checks["flag_change"] = (
        record_flag_change("checkout", False, True, source="config")
        and get_breadcrumbs()[0]["category"] == "feature_flag"
        and get_breadcrumbs()[0]["data"]["current"] is True
    )

    requests: list[dict[str, str]] = []
    payload = {
        "flags": [
            {
                "key": "remote-ui",
                "variants": {"off": False, "on": True},
                "default_variant": "off",
                "rollout": 1.0,
            }
        ]
    }

    class FlagHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            requests.append(
                {
                    "path": self.path,
                    "auth": self.headers.get("Authorization", ""),
                    "if_none_match": self.headers.get("If-None-Match", ""),
                }
            )
            if self.path == "/bad":
                body = b'{"flags": [{"key": "broken"}]}'
            else:
                body = json.dumps(payload).encode("utf-8")
            if self.headers.get("If-None-Match") == '"v1"':
                self.send_response(304)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("ETag", '"v1"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt: str, *args: Any) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), FlagHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    with tempfile.TemporaryDirectory() as directory:
        cache = Path(directory) / "flags.json"
        provider = RemoteFlagProvider(
            f"http://127.0.0.1:{server.server_port}/flags",
            token="secret",
            cache_path=str(cache),
        )
        try:
            first_remote = provider.fetch()
            second_remote = provider.fetch()
            remote_client = FeatureFlagClient([])
            checks["remote"] = (
                len(first_remote) == 1
                and first_remote["remote-ui"].variants["on"] is True
                and requests[0]["auth"] == "Bearer secret"
                and requests[1]["if_none_match"] == '"v1"'
                and second_remote.keys() == first_remote.keys()
                and remote_client.refresh(provider) == 1
                and remote_client.boolean(
                    "remote-ui",
                    FeatureContext(user_hash="user-a"),
                )
                in {True, False}
            )
            checks["remote_cache"] = (
                cache.is_file()
                and stat.S_IMODE(cache.stat().st_mode) == 0o600
                and "remote-ui" in RemoteFlagProvider(
                    f"http://127.0.0.1:{server.server_port}/flags",
                    cache_path=str(cache),
                ).cached()
            )
            bad = RemoteFlagProvider(
                f"http://127.0.0.1:{server.server_port}/bad",
            )
            checks["remote_invalid"] = _raises(bad.fetch)
        finally:
            server.shutdown()
            server.server_close()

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
