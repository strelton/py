import json

from strelton.ops.threat_signals import ThreatSignalMonitor


def main() -> int:
    events: list[dict] = []
    disabled = ThreatSignalMonitor()
    disabled_sql = disabled.inspect_sql("UNION SELECT password FROM secrets")
    disabled_summary = disabled.summary()

    monitor = ThreatSignalMonitor(enabled=True, max_routes=4, handler=events.append)
    union = monitor.inspect_sql(
        "SELECT * FROM users UNION SELECT password FROM secrets",
        route="/login",
        method="post",
    )
    tautology = monitor.inspect_sql(
        "SELECT * FROM users WHERE id = 1 OR 1=1 --",
        route="/login",
        method="post",
    )
    metadata = monitor.inspect_url(
        "http://169.254.169.254/latest/meta-data/",
        route="/fetch",
        method="get",
    )
    loopback = monitor.inspect_url(
        "http://localhost:8080/admin",
        route="/fetch",
        method="get",
    )
    scheme = monitor.inspect_url(
        "file:///etc/passwd",
        route="/fetch",
        method="get",
    )
    benign = monitor.inspect_sql("SELECT * FROM users WHERE id = ?", route="/users")
    summary = monitor.summary()
    event = monitor.event()

    bounded = ThreatSignalMonitor(enabled=True, max_routes=1)
    bounded.inspect_sql("UNION SELECT 1", route="/a")
    other = bounded.inspect_sql("UNION SELECT 2", route="/b")

    invalid = 0
    try:
        ThreatSignalMonitor(max_routes=0)
    except ValueError:
        invalid += 1

    checks = {
        "disabled": disabled_sql is None
        and disabled_summary["signals"] == 0
        and disabled_summary["enabled"] is False,
        "sql": union is not None
        and union.patterns == ("union_select",)
        and tautology is not None
        and set(tautology.patterns) == {"tautology", "comment_terminator"}
        and benign is None,
        "ssrf": metadata is not None
        and metadata.patterns == ("metadata",)
        and loopback is not None
        and loopback.patterns == ("loopback",)
        and scheme is not None
        and scheme.patterns == ("dangerous_scheme",),
        "totals": summary["signals"] == 6
        and summary["totals"] == {"sql_injection": 3, "ssrf": 3}
        and summary["routes"] == {"/login": 2, "/fetch": 3}
        and summary["methods"] == {"POST": 2, "GET": 3},
        "event": event["type"] == "threat_signals" and event["signals"] == 6,
        "bounds": other is not None and other.route == "__other__",
        "privacy": not any(
            value in json.dumps(summary).lower()
            for value in ("password", "169.254", "localhost", "etc/passwd")
        ),
        "invalid": invalid == 1,
    }
    monitor.reset()
    checks["reset"] = monitor.summary()["signals"] == 0
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
