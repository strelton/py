import json

from strelton.ops.supply_chain import (
    DistributionInfo,
    audit_distributions,
    normalise_distribution,
    scan_installed,
    supply_chain_event,
)


def main() -> int:
    distributions = (
        DistributionInfo("requests", "2.32.0", ("requests",)),
        DistributionInfo("Requests", "2.31.0", ("requests",)),
        DistributionInfo("reqeusts", "1.0.0", ("reqeusts",)),
        DistributionInfo("", "1.0"),
        DistributionInfo("safe-pkg", "1.0", ("safe_pkg",)),
    )
    report = audit_distributions(
        distributions,
        trusted_names=("requests", "numpy"),
        site_packages_entries=(
            "requests",
            "safe_pkg",
            "evil_pkg",
            "__pycache__",
            "something.dist-info",
        ),
    )
    kinds = [item.kind for item in report.findings]
    events: list[dict] = []
    event = supply_chain_event(report, handler=events.append)
    truncated = audit_distributions(
        distributions,
        trusted_names=("requests",),
        site_packages_entries=("evil_pkg",),
        max_findings=2,
    )
    installed = scan_installed(trusted_names=("strelton",))

    invalid = 0
    try:
        audit_distributions(distributions, max_findings=0)
    except ValueError:
        invalid += 1

    checks = {
        "normalise": normalise_distribution("Foo_Bar.Baz") == "foo-bar-baz",
        "findings": report.scanned == 5
        and report.trusted == 2
        and kinds.count("missing_metadata") == 1
        and kinds.count("duplicate_distribution") == 1
        and kinds.count("typosquat") == 1
        and kinds.count("unexpected_site_packages_entry") == 1,
        "truncated": len(truncated.findings) == 2 and truncated.truncated == 2,
        "installed": installed.trusted == 1
        and installed.scanned >= 0
        and installed.truncated == 0,
        "event": event["type"] == "supply_chain"
        and events[0]["scanned"] == 5
        and "safe-pkg" not in json.dumps(event["findings"]),
        "invalid": invalid == 1,
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
