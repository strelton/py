import importlib.metadata
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional

_IGNORED_ENTRIES = (
    "__pycache__",
    "sitecustomize.py",
    "usercustomize.py",
    "_virtualenv.py",
    "distutils-precedence.pth",
)


@dataclass(frozen=True)
class DistributionInfo:
    name: str
    version: str
    top_level: tuple[str, ...] = ()
    files: tuple[str, ...] = ()


@dataclass(frozen=True)
class SupplyChainFinding:
    kind: str
    name: str
    detail: str
    severity: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "name": self.name,
            "detail": self.detail,
            "severity": self.severity,
        }


@dataclass(frozen=True)
class SupplyChainReport:
    findings: tuple[SupplyChainFinding, ...]
    scanned: int
    trusted: int
    truncated: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "findings": [item.as_dict() for item in self.findings],
            "scanned": self.scanned,
            "trusted": self.trusted,
            "truncated": self.truncated,
        }


def normalise_distribution(name: str) -> str:
    return str(name).strip().lower().replace("_", "-").replace(".", "-")


def audit_distributions(
    distributions: Iterable[DistributionInfo],
    *,
    trusted_names: Iterable[str] = (),
    site_packages_entries: Optional[Iterable[str]] = None,
    max_findings: int = 100,
) -> SupplyChainReport:
    if max_findings < 1:
        raise ValueError("max_findings must be positive")
    trusted = {
        normalise_distribution(name)
        for name in trusted_names
        if isinstance(name, str) and name.strip()
    }
    items = list(distributions)
    findings: list[SupplyChainFinding] = []
    seen: dict[str, list[str]] = {}
    owned: set[str] = set()
    for item in items:
        name = str(item.name).strip()
        version = str(item.version).strip()
        if not name:
            findings.append(
                SupplyChainFinding(
                    "missing_metadata", "", "distribution has no name", "error"
                )
            )
            continue
        key = normalise_distribution(name)
        seen.setdefault(key, []).append(version or "unknown")
        owned.add(key)
        owned.update(normalise_distribution(value) for value in item.top_level if value)
        if not version:
            findings.append(
                SupplyChainFinding(
                    "missing_metadata", name, "distribution has no version", "warning"
                )
            )
    for key, versions in sorted(seen.items()):
        if len(versions) > 1:
            findings.append(
                SupplyChainFinding(
                    "duplicate_distribution",
                    key,
                    f"{len(versions)} installed distributions share this name",
                    "warning",
                )
            )
    if trusted:
        for key in sorted(seen):
            if key in trusted or len(key) < 4:
                continue
            for trusted_name in sorted(trusted):
                if abs(len(key) - len(trusted_name)) > 1:
                    continue
                if _distance(key, trusted_name) <= 1:
                    findings.append(
                        SupplyChainFinding(
                            "typosquat",
                            key,
                            f"close to trusted name {trusted_name}",
                            "warning",
                        )
                    )
                    break
    if site_packages_entries is not None:
        for entry in site_packages_entries:
            name = str(entry).strip()
            if not name or _ignored(name):
                continue
            if normalise_distribution(name) not in owned:
                findings.append(
                    SupplyChainFinding(
                        "unexpected_site_packages_entry",
                        name,
                        "top-level entry is not owned by an installed distribution",
                        "warning",
                    )
                )
    truncated = max(0, len(findings) - max_findings)
    return SupplyChainReport(
        tuple(findings[:max_findings]),
        scanned=len(items),
        trusted=len(trusted),
        truncated=truncated,
    )


def scan_installed(
    *,
    trusted_names: Iterable[str] = (),
    site_packages: Optional[str] = None,
    max_findings: int = 100,
) -> SupplyChainReport:
    distributions: list[DistributionInfo] = []
    for dist in importlib.metadata.distributions():
        try:
            name = str(dist.metadata["Name"] or "")
        except KeyError:
            name = ""
        version = str(dist.version or "")
        top_level = tuple(
            line.strip()
            for line in (dist.read_text("top_level.txt") or "").splitlines()
            if line.strip()
        )
        distributions.append(DistributionInfo(name, version, top_level))
    entries = None
    if site_packages is not None:
        entries = tuple(path.name for path in Path(site_packages).iterdir())
    return audit_distributions(
        distributions,
        trusted_names=trusted_names,
        site_packages_entries=entries,
        max_findings=max_findings,
    )


def supply_chain_event(
    report: SupplyChainReport,
    *,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> dict[str, Any]:
    event = {"type": "supply_chain", **report.as_dict()}
    if handler is not None:
        handler(event)
    return event


def _ignored(name: str) -> bool:
    if name in _IGNORED_ENTRIES:
        return True
    return name.endswith((".dist-info", ".egg-info", ".pth"))


def _distance(left: str, right: str) -> int:
    rows = [[0] * (len(right) + 1) for _ in range(len(left) + 1)]
    for index in range(len(left) + 1):
        rows[index][0] = index
    for index in range(len(right) + 1):
        rows[0][index] = index
    for i in range(1, len(left) + 1):
        for j in range(1, len(right) + 1):
            cost = 0 if left[i - 1] == right[j - 1] else 1
            rows[i][j] = min(
                rows[i - 1][j] + 1,
                rows[i][j - 1] + 1,
                rows[i - 1][j - 1] + cost,
            )
            if (
                i > 1
                and j > 1
                and left[i - 1] == right[j - 2]
                and left[i - 2] == right[j - 1]
            ):
                rows[i][j] = min(rows[i][j], rows[i - 2][j - 2] + 1)
    return rows[len(left)][len(right)]


__all__ = [
    "DistributionInfo",
    "SupplyChainFinding",
    "SupplyChainReport",
    "audit_distributions",
    "normalise_distribution",
    "scan_installed",
    "supply_chain_event",
]
