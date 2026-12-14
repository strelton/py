import json
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
VERSION = "1.3.1"


def main() -> int:
    checks: dict[str, bool] = {}
    with tempfile.TemporaryDirectory() as directory:
        base = Path(directory)
        artifacts = base / "artifacts"
        artifacts.mkdir()
        wheel = artifacts / f"strelton-{VERSION}-py3-none-any.whl"
        sdist = artifacts / f"strelton-{VERSION}.tar.gz"
        wheel.write_bytes(b"wheel bytes")
        sdist.write_bytes(b"sdist bytes")
        output = base / "out"
        completed = subprocess.run(
            [
                sys.executable,
                str(REPO / "tools" / "pack_release.py"),
                "--version",
                VERSION,
                "--artifacts-dir",
                str(artifacts),
                "--output-dir",
                str(output),
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        checks["exit"] = completed.returncode == 0
        try:
            release = json.loads(completed.stdout)
        except ValueError:
            release = {}
        checks["release_version"] = release.get("version") == VERSION
        checks["artifact_count"] = len(release.get("artifacts", [])) == 2
        tar_path = output / f"strelton-{VERSION}-release.tar.gz"
        zip_path = output / f"strelton-{VERSION}-release.zip"
        checks["tar_exists"] = tar_path.is_file()
        checks["zip_exists"] = zip_path.is_file()
        names: set[str] = set()
        if tar_path.is_file():
            with tarfile.open(tar_path, "r:gz") as archive:
                names = set(archive.getnames())
                checks["readme"] = f"strelton-{VERSION}/README.md" in names
                checks["license"] = f"strelton-{VERSION}/LICENSE" in names
                checks["changelog"] = f"strelton-{VERSION}/CHANGELOG.md" in names
                checks["adr"] = (
                    f"strelton-{VERSION}/docs/adr/0084-v1-release.md" in names
                )
                checks["artifact"] = (
                    f"strelton-{VERSION}/artifacts/{wheel.name}" in names
                )
                checks["release_json"] = f"strelton-{VERSION}/RELEASE.json" in names
                checks["sums"] = f"strelton-{VERSION}/SHA256SUMS" in names
                checks["evidence"] = (
                    f"strelton-{VERSION}/docs/workbook/EVIDENCE/baseline/JOBS.md"
                    in names
                )
        if zip_path.is_file():
            with zipfile.ZipFile(zip_path) as archive:
                checks["zip_read"] = len(archive.namelist()) == len(names)
        checks["commit"] = bool(release.get("commit"))
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
