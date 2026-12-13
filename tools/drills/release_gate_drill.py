import io
import json
import tarfile
import tempfile
import zipfile
from pathlib import Path

import release_gate


def _wheel(path: Path, version: str, *, py_typed: bool = True, metadata: str = "") -> None:
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("strelton/__init__.py", "")
        if py_typed:
            archive.writestr("strelton/py.typed", "")
        archive.writestr(
            f"strelton-{version}.dist-info/METADATA",
            metadata or f"Metadata-Version: 2.1\nName: strelton\nVersion: {version}\n",
        )


def _sdist(path: Path, version: str) -> None:
    files = {
        f"strelton-{version}/pyproject.toml": b"[project]\n",
        f"strelton-{version}/__init__.py": b"",
    }
    with tarfile.open(path, "w:gz") as archive:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))


def main() -> int:
    version = release_gate.version_from_init()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        wheel = root / f"strelton-{version}-py3-none-any.whl"
        sdist = root / f"strelton-{version}.tar.gz"
        _wheel(wheel, version)
        _sdist(sdist, version)

        info = release_gate.wheel_info(wheel, version)
        source = release_gate.sdist_info(sdist, version)
        provenance, problems = release_gate.gate(
            version,
            [wheel, sdist],
            require_clean=False,
            require_tag=False,
        )
        sbom = release_gate._sbom(provenance)

        bad_wheel = root / f"strelton-{version}-bad.whl"
        _wheel(bad_wheel, version, py_typed=False, metadata="Version: 0.0.0\n")
        bad = release_gate.wheel_info(bad_wheel, version)
        pth_wheel = root / f"strelton-{version}-pth.whl"
        with zipfile.ZipFile(pth_wheel, "w") as archive:
            archive.writestr("strelton/__init__.py", "")
            archive.writestr("strelton/py.typed", "")
            archive.writestr("strelton/evil.pth", "import os")
            archive.writestr(
                f"strelton-{version}.dist-info/METADATA",
                f"Metadata-Version: 2.1\nName: strelton\nVersion: {version}\n",
            )
        pth = release_gate.wheel_info(pth_wheel, version)

    checks = {
        "wheel": info["files"] == 3
        and info["problems"] == []
        and info["sha256"]
        and info["bytes"] > 0,
        "sdist": source["files"] == 2
        and source["problems"] == []
        and bool(source["sha256"]),
        "gate": problems == []
        and provenance["version"] == version
        and len(provenance["artifacts"]) == 2
        and provenance["versions"]["init"] == version
        and provenance["evidence"]["drill_directories"] >= 1,
        "sbom": sbom["spdxVersion"] == "SPDX-2.3"
        and len(sbom["files"]) == 2
        and sbom["packages"][0]["versionInfo"] == version,
        "bad": any("py.typed" in item for item in bad["problems"])
        and any("metadata version" in item for item in bad["problems"])
        and any(".pth" in item for item in pth["problems"]),
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
