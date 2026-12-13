#!/usr/bin/env python3
import argparse
import hashlib
import json
import platform
import re
import subprocess
import sys
import tarfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "packages" / "strelton"
DOCS = ROOT / "docs" / "release"


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def version_from_init() -> str:
    match = re.search(r'^__version__ = "([^"]+)"', read_text(PACKAGE / "__init__.py"), re.M)
    return match.group(1) if match else ""


def version_from_pyproject() -> str:
    match = re.search(r'^version = "([^"]+)"', read_text(PACKAGE / "pyproject.toml"), re.M)
    return match.group(1) if match else ""


def version_from_lock() -> str:
    match = re.search(
        r'name = "strelton"\nversion = "([^"]+)"',
        read_text(ROOT / "uv.lock"),
    )
    return match.group(1) if match else ""


def version_from_drills() -> str:
    path = ROOT / "tools" / "drillkit" / "drills.py"
    match = re.search(r'^CORE_VERSION = "([^"]+)"', read_text(path), re.M)
    return match.group(1) if match else ""


def changelog_has(version: str) -> bool:
    return f"## [{version}]" in read_text(ROOT / "CHANGELOG.md")


def git(*args: str) -> str:
    return subprocess.check_output(
        ["git", *args],
        cwd=ROOT,
        text=True,
        stderr=subprocess.DEVNULL,
    ).strip()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def wheel_info(path: Path, version: str) -> dict[str, Any]:
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        uncompressed = sum(info.file_size for info in archive.infolist())
        problems = []
        if not any(name.endswith("strelton/py.typed") for name in names):
            problems.append("missing py.typed")
        if any(name.endswith(".pth") for name in names):
            problems.append("contains .pth")
        if any(
            name in {"strelton/pyproject.toml", "strelton/PKG-INFO"}
            for name in names
        ):
            problems.append("package metadata inside package root")
        if not any(name == "strelton/__init__.py" for name in names):
            problems.append("missing strelton/__init__.py")
        metadata = next((name for name in names if name.endswith(".dist-info/METADATA")), "")
        metadata_version = ""
        if metadata:
            text = archive.read(metadata).decode("utf-8", "replace")
            match = re.search(r"^Version: (.+)$", text, re.M)
            metadata_version = match.group(1).strip() if match else ""
        if metadata_version != version:
            problems.append(f"metadata version {metadata_version!r}")
    return {
        "file": path.name,
        "bytes": path.stat().st_size,
        "uncompressed_bytes": uncompressed,
        "files": len(names),
        "sha256": sha256(path),
        "problems": problems,
    }


def sdist_info(path: Path, version: str) -> dict[str, Any]:
    with tarfile.open(path, "r:gz") as archive:
        members = archive.getmembers()
        names = [member.name for member in members]
        uncompressed = sum(member.size for member in members)
    problems = []
    if not any(name.endswith("pyproject.toml") for name in names):
        problems.append("missing pyproject.toml")
    if not any(
        name.endswith("/__init__.py") or name.endswith("strelton/__init__.py")
        for name in names
    ):
        problems.append("missing package __init__.py")
    if not any(version in name for name in names):
        problems.append("version not present in sdist path")
    return {
        "file": path.name,
        "bytes": path.stat().st_size,
        "uncompressed_bytes": uncompressed,
        "files": len(names),
        "sha256": sha256(path),
        "problems": problems,
    }


def evidence_index() -> dict[str, Any]:
    baseline = ROOT / "docs" / "workbook" / "EVIDENCE" / "baseline"
    drills = ROOT / "docs" / "workbook" / "EVIDENCE" / "drills"
    baseline_count = len(list(baseline.glob("*.md"))) if baseline.exists() else 0
    drill_count = (
        len([path for path in drills.iterdir() if path.is_dir()])
        if drills.exists()
        else 0
    )
    return {
        "baseline_documents": baseline_count,
        "drill_directories": drill_count,
    }


def gate(
    version: str,
    artifacts: list[Path],
    *,
    require_clean: bool,
    require_tag: bool,
) -> tuple[dict[str, Any], list[str]]:
    problems: list[str] = []
    versions = {
        "init": version_from_init(),
        "pyproject": version_from_pyproject(),
        "uv.lock": version_from_lock(),
        "drillkit": version_from_drills(),
        "changelog": version if changelog_has(version) else "",
    }
    for label, value in versions.items():
        if value != version:
            problems.append(f"version mismatch in {label}: {value!r}")
    commit = git("rev-parse", "HEAD")
    tag = f"v{version}"
    tag_commit = ""
    try:
        tag_commit = git("rev-parse", "-q", "--verify", f"refs/tags/{tag}^{{commit}}")
    except subprocess.CalledProcessError:
        if require_tag:
            problems.append(f"missing tag {tag}")
    if tag_commit and tag_commit != commit:
        problems.append(f"tag {tag} does not point at HEAD")
    if require_clean and git("status", "--porcelain"):
        problems.append("working tree is dirty")

    wheels = [path for path in artifacts if path.suffix == ".whl"]
    sdists = [path for path in artifacts if path.name.endswith(".tar.gz")]
    if len(wheels) != 1:
        problems.append(f"expected one wheel, found {len(wheels)}")
    if len(sdists) != 1:
        problems.append(f"expected one sdist, found {len(sdists)}")
    wheel = wheel_info(wheels[0], version) if wheels else {}
    sdist = sdist_info(sdists[0], version) if sdists else {}
    for item in (wheel, sdist):
        problems.extend(item.get("problems", []))
    provenance = {
        "schema": "strelton-release-provenance/1",
        "package": "strelton",
        "version": version,
        "commit": commit,
        "tag": tag,
        "tag_commit": tag_commit,
        "builder": "OpenHands",
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "system": platform.system(),
        "machine": platform.machine(),
        "versions": versions,
        "artifacts": [wheel, sdist],
        "evidence": evidence_index(),
        "problems": problems,
    }
    return provenance, problems


def write_reports(provenance: dict[str, Any]) -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    version = provenance["version"]
    artifacts = provenance["artifacts"]
    size_lines = [
        f"# Size table — {version}",
        "",
        "Generated by `tools/release_gate.py`. Sizes are for the artifacts in the",
        "release candidate directory.",
        "",
        "| Artifact | Compressed | Uncompressed | Files | SHA-256 |",
        "|---|---:|---:|---:|---|",
    ]
    for item in artifacts:
        size_lines.append(
            "| {file} | {bytes:,} B | {uncompressed_bytes:,} B | {files} | `{sha256}` |".format(
                **item
            )
        )
    size_lines.extend(
        [
            "",
            "The wheel contains the package and `py.typed`. It contains no",
            "`pyproject.toml` or `PKG-INFO` inside the package root.",
            "",
        ]
    )
    (DOCS / "SIZE.md").write_text("\n".join(size_lines), encoding="utf-8")

    provenance_lines = [
        f"# Provenance — {version}",
        "",
        f"- Commit: `{provenance['commit']}`",
        f"- Tag: `{provenance['tag']}`",
        f"- Builder: {provenance['builder']}",
        f"- Built at: {provenance['built_at']}",
        f"- Python: {provenance['implementation']} {provenance['python']}",
        f"- System: {provenance['system']} {provenance['machine']}",
        "",
        "## Artifacts",
        "",
        "| Artifact | Bytes | Files | SHA-256 |",
        "|---|---:|---:|---|",
    ]
    for item in artifacts:
        provenance_lines.append(
            f"| {item['file']} | {item['bytes']:,} | {item['files']} | `{item['sha256']}` |"
        )
    provenance_lines.extend(
        [
            "",
            "## Gate",
            "",
            f"- Version sources: {json.dumps(provenance['versions'], sort_keys=True)}",
            f"- Evidence: {json.dumps(provenance['evidence'], sort_keys=True)}",
            f"- Problems: {len(provenance['problems'])}",
            "",
        ]
    )
    (DOCS / "PROVENANCE.md").write_text("\n".join(provenance_lines), encoding="utf-8")
    (DOCS / "SBOM.json").write_text(
        json.dumps(_sbom(provenance), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (DOCS / "provenance.json").write_text(
        json.dumps(provenance, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _sbom(provenance: dict[str, Any]) -> dict[str, Any]:
    return {
        "spdxVersion": "SPDX-2.3",
        "dataLicense": "CC0-1.0",
        "SPDXID": "SPDXRef-DOCUMENT",
        "name": f"strelton-{provenance['version']}",
        "documentNamespace": (
            f"https://github.com/strelton/py/releases/tag/{provenance['tag']}"
        ),
        "creationInfo": {
            "created": provenance["built_at"],
            "creators": ["Tool: strelton-release-gate"],
        },
        "packages": [
            {
                "SPDXID": "SPDXRef-Package-strelton",
                "name": "strelton",
                "versionInfo": provenance["version"],
                "downloadLocation": "NOASSERTION",
                "filesAnalyzed": True,
                "licenseConcluded": "NOASSERTION",
                "licenseDeclared": "NOASSERTION",
            }
        ],
        "files": [
            {
                "SPDXID": f"SPDXRef-File-{index}",
                "fileName": item["file"],
                "checksums": [
                    {"algorithm": "SHA256", "checksumValue": item["sha256"]}
                ],
            }
            for index, item in enumerate(provenance["artifacts"], start=1)
        ],
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Strelton release gate")
    parser.add_argument("--version", required=True)
    parser.add_argument("--artifacts-dir", type=Path, required=True)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--allow-dirty", action="store_true")
    parser.add_argument("--allow-missing-tag", action="store_true")
    args = parser.parse_args(argv)
    version = args.version.strip()
    artifacts = sorted(
        path
        for path in args.artifacts_dir.iterdir()
        if path.is_file()
        and (
            path.name == f"strelton-{version}.tar.gz"
            or (
                path.suffix == ".whl"
                and path.name.startswith(f"strelton-{version}-")
            )
        )
    )
    provenance, problems = gate(
        version,
        artifacts,
        require_clean=not args.allow_dirty,
        require_tag=not args.allow_missing_tag,
    )
    if args.write:
        write_reports(provenance)
    print(
        json.dumps(
            {
                "version": version,
                "artifacts": [item["file"] for item in provenance["artifacts"]],
                "problems": problems,
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
