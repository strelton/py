import json

from strelton.safe_value import (
    SafeValuePolicy,
    register_representer,
    sanitize,
)


class HostileRepr:
    calls = 0

    def __repr__(self) -> str:
        HostileRepr.calls += 1
        raise RuntimeError("repr called")


class HostileStr:
    calls = 0

    def __str__(self) -> str:
        HostileStr.calls += 1
        raise RuntimeError("str called")


class HostileFormat:
    calls = 0

    def __format__(self, spec: str) -> str:
        HostileFormat.calls += 1
        raise RuntimeError("format called")


class HostileIter:
    def __iter__(self):
        raise RuntimeError("iter called")


class HostileLen:
    def __len__(self) -> int:
        raise RuntimeError("len called")


class HostileMapping(dict):
    def items(self):
        raise RuntimeError("items called")


class HostileError(Exception):
    def __str__(self) -> str:
        raise RuntimeError("str called")


class Represented:
    pass


def bad_representer(value):
    raise RuntimeError("representer called")


def main() -> int:
    register_representer(Represented, bad_representer)
    payload = {
        "repr": HostileRepr(),
        "str": HostileStr(),
        "format": HostileFormat(),
        "iter": HostileIter(),
        "len": HostileLen(),
        "mapping": HostileMapping({"a": 1}),
        "bytes": b"\x00secret",
        "big": "x" * 5000,
        "exc": HostileError("boom"),
        "represented": Represented(),
    }
    payload["recursive"] = payload
    output = sanitize(payload)
    encoded = json.dumps(output, sort_keys=True)
    checks = {
        "json": bool(encoded),
        "repr_calls": HostileRepr.calls == 0,
        "str_calls": HostileStr.calls == 0,
        "format_calls": HostileFormat.calls == 0,
        "mapping_items_bypassed": output["mapping"].get("a") == 1,
        "cycle_marked": isinstance(output["recursive"], dict),
        "bytes_length": output["bytes"].get("length") == 7,
        "big_truncated": output["big"].endswith("...[truncated]"),
        "exception_type": output["exc"].get("__type__", "").endswith("HostileError"),
        "representer_guarded": output["represented"].get("__representer__") == "error",
        "depth_limit": sanitize(
            {"a": {"b": {"c": 1}}}, SafeValuePolicy(max_depth=1)
        )["a"]["b"]
        == {"__truncated__": "depth"},
        "denylist": sanitize(
            {"password": "x"}, SafeValuePolicy(denylist=frozenset({"password"}))
        )["password"]
        == "[Filtered]",
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
