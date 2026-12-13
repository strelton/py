import datetime
import os
import platform
import re
from collections.abc import Mapping
from typing import Any, Optional

_PYTHON_EOL = {
    "3.8": "2024-10-07",
    "3.9": "2025-10-31",
    "3.10": "2026-10-04",
    "3.11": "2027-10-24",
    "3.12": "2028-10-31",
    "3.13": "2029-10-31",
    "3.14": "2030-10-31",
}
_DEFAULT_EOL: dict[str, dict[str, str]] = {
    "django": {
        "4.2": "2026-04-01",
        "5.0": "2025-04-01",
        "5.1": "2025-12-01",
        "5.2": "2028-04-01",
    },
}
_APPROACHING_DAYS = 90
_RATE_KEYS = ("STRELTON_SAMPLE_RATE", "STRELTON_TRACES_SAMPLE_RATE")


def audit_python(
    now: Optional[datetime.date] = None,
    eol: Optional[Mapping[str, str]] = None,
) -> dict[str, Any]:
    today = now or datetime.date.today()
    table = dict(_PYTHON_EOL if eol is None else eol)
    major, minor = platform.python_version_tuple()[:2]
    version = f"{major}.{minor}"
    date = _parse_date(table.get(version))
    return _entry("python", version, date, today)


def audit_dependencies(
    distributions: Optional[list[dict[str, Any]]] = None,
    *,
    eol: Optional[Mapping[str, Mapping[str, str]]] = None,
    now: Optional[datetime.date] = None,
    approaching_days: int = _APPROACHING_DAYS,
) -> list[dict[str, Any]]:
    today = now or datetime.date.today()
    if distributions is None:
        from .inventory import import_inventory

        distributions = import_inventory()["loaded_distributions"]
    table = _DEFAULT_EOL if eol is None else eol
    result: list[dict[str, Any]] = []
    for distribution in distributions:
        name = str(distribution.get("name", "")).strip()
        version = str(distribution.get("version", "unknown")).strip()
        if not name:
            continue
        date = _eol_for(name, version, table)
        result.append(
            _entry(name, version, date, today, approaching_days=approaching_days)
        )
    return sorted(result, key=lambda item: (item["status"] != "eol", item["name"]))


def audit_config(
    env: Optional[Mapping[str, str]] = None,
) -> list[dict[str, Any]]:
    values = os.environ if env is None else env
    findings: list[dict[str, Any]] = []
    environment = values.get("STRELTON_ENVIRONMENT", "").lower()
    production = environment in {"production", "prod"}
    if _truthy(values.get("STRELTON_DEBUG")) and production:
        findings.append(
            _finding(
                "STRELTON_DEBUG",
                "warning",
                "debug is enabled in production",
            )
        )
    if _truthy(values.get("STRELTON_LOCALS")) and not values.get(
        "STRELTON_LOCALS_ALLOWLIST", ""
    ).strip():
        findings.append(
            _finding(
                "STRELTON_LOCALS_ALLOWLIST",
                "warning",
                "locals collection is enabled without an allowlist",
            )
        )
    if _truthy(values.get("STRELTON_SOURCE_CONTEXT")) and production:
        findings.append(
            _finding(
                "STRELTON_SOURCE_CONTEXT",
                "warning",
                "source context is enabled in production",
            )
        )
    for key in _RATE_KEYS:
        raw = values.get(key)
        if raw is None or not str(raw).strip():
            continue
        try:
            rate = float(raw)
        except (TypeError, ValueError):
            findings.append(_finding(key, "error", "sample rate is not a number"))
            continue
        if not 0.0 <= rate <= 1.0:
            findings.append(
                _finding(key, "error", "sample rate is outside zero through one")
            )
    return findings


def dependency_report(
    *,
    distributions: Optional[list[dict[str, Any]]] = None,
    eol: Optional[Mapping[str, Mapping[str, str]]] = None,
    env: Optional[Mapping[str, str]] = None,
    now: Optional[datetime.date] = None,
) -> dict[str, Any]:
    python = audit_python(now)
    packages = audit_dependencies(
        distributions,
        eol=eol,
        now=now,
    )
    config_findings = audit_config(env)
    return {
        "python": python,
        "packages": packages,
        "config_findings": config_findings,
        "eol_packages": [item["name"] for item in packages if item["status"] == "eol"],
        "ok": python["status"] != "eol"
        and not any(item["status"] == "eol" for item in packages)
        and not any(item["severity"] == "error" for item in config_findings),
    }


def _entry(
    name: str,
    version: str,
    eol: Optional[datetime.date],
    today: datetime.date,
    *,
    approaching_days: int = _APPROACHING_DAYS,
) -> dict[str, Any]:
    if eol is None:
        status = "unknown"
        days = None
    else:
        days = (eol - today).days
        if eol <= today:
            status = "eol"
        elif days <= approaching_days:
            status = "approaching"
        else:
            status = "supported"
    return {
        "name": name,
        "version": version,
        "eol": eol.isoformat() if eol else None,
        "status": status,
        "days_remaining": days,
    }


def _eol_for(
    name: str,
    version: str,
    table: Mapping[str, Mapping[str, str]],
) -> Optional[datetime.date]:
    versions = table.get(name.lower())
    if not versions:
        return None
    key = version.lower()
    raw = versions.get(key)
    if raw is None:
        parts = _version_key(version)
        if len(parts) >= 2:
            raw = versions.get(f"{parts[0]}.{parts[1]}")
        if raw is None and parts:
            raw = versions.get(str(parts[0]))
    return _parse_date(raw)


def _version_key(value: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", value))


def _parse_date(value: Any) -> Optional[datetime.date]:
    if value is None:
        return None
    try:
        return datetime.date.fromisoformat(str(value))
    except ValueError:
        return None


def _truthy(value: Any) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _finding(key: str, severity: str, message: str) -> dict[str, str]:
    return {"key": key, "severity": severity, "message": message}


__all__ = [
    "audit_config",
    "audit_dependencies",
    "audit_python",
    "dependency_report",
]
