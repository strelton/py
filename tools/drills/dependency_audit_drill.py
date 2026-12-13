import contextlib
import datetime
import io
import json
import platform

from strelton import cli
from strelton.dependency_audit import (
    audit_config,
    audit_dependencies,
    audit_python,
    dependency_report,
)

NOW = datetime.date(2026, 12, 13)


def main() -> int:
    checks: dict[str, bool] = {}
    major, minor, *_ = platform.python_version_tuple()
    python = audit_python(NOW, eol={f"{major}.{minor}": "2026-01-01"})
    checks["python_eol"] = python["status"] == "eol"
    checks["python_supported"] = (
        audit_python(NOW, eol={f"{major}.{minor}": "2030-01-01"})["status"]
        == "supported"
    )
    checks["python_approaching"] = (
        audit_python(NOW, eol={f"{major}.{minor}": "2027-01-01"})["status"]
        == "approaching"
    )

    distributions = [
        {"name": "django", "version": "4.2.1"},
        {"name": "flask", "version": "3.0"},
        {"name": "mystery", "version": "1.0"},
    ]
    packages = audit_dependencies(
        distributions,
        eol={
            "django": {"4.2": "2026-04-01"},
            "flask": {"3.0": "2027-06-01"},
        },
        now=NOW,
    )
    checks["packages"] = (
        [item["status"] for item in packages] == ["eol", "supported", "unknown"]
        and packages[0]["name"] == "django"
        and packages[0]["days_remaining"] < 0
    )
    bundled = audit_dependencies(
        [{"name": "django", "version": "4.2.1"}],
        now=NOW,
    )
    checks["bundled_eol"] = bundled[0]["status"] == "eol"

    findings = audit_config(
        {
            "STRELTON_ENVIRONMENT": "production",
            "STRELTON_DEBUG": "true",
            "STRELTON_LOCALS": "1",
            "STRELTON_LOCALS_ALLOWLIST": "",
            "STRELTON_SOURCE_CONTEXT": "on",
            "STRELTON_SAMPLE_RATE": "2",
            "STRELTON_TRACES_SAMPLE_RATE": "not-a-number",
        }
    )
    checks["config"] = {
        "STRELTON_DEBUG",
        "STRELTON_LOCALS_ALLOWLIST",
        "STRELTON_SOURCE_CONTEXT",
        "STRELTON_SAMPLE_RATE",
        "STRELTON_TRACES_SAMPLE_RATE",
    } == {finding["key"] for finding in findings}
    checks["config_clean"] = audit_config(
        {
            "STRELTON_ENVIRONMENT": "development",
            "STRELTON_SAMPLE_RATE": "0.25",
        }
    ) == []

    report = dependency_report(
        distributions=distributions,
        eol={"django": {"4.2": "2026-04-01"}},
        env={"STRELTON_ENVIRONMENT": "production", "STRELTON_DEBUG": "true"},
        now=NOW,
    )
    checks["report"] = (
        report["ok"] is False
        and report["eol_packages"] == ["django"]
        and report["python"]["status"] in {"supported", "approaching", "unknown"}
    )
    clean = dependency_report(
        distributions=[{"name": "mystery", "version": "1.0"}],
        env={},
        now=NOW,
    )
    checks["report_clean"] = clean["ok"] is True

    payload = _cli(["--json", "deps", "audit"])
    checks["cli"] = (
        payload["ok"] in {True, False}
        and "python" in payload
        and "config_findings" in payload
    )

    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _cli(argv) -> dict:
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        code = cli.main(argv)
    if code != 0:
        raise RuntimeError(f"cli failed with {code}")
    return json.loads(output.getvalue())


if __name__ == "__main__":
    raise SystemExit(main())
