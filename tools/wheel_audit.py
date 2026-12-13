#!/usr/bin/env python3
import re
import sys
import zipfile
from pathlib import Path

FORBIDDEN_NAME_TOKENS = ("test", "spec", "mock")
SECRET_PATTERNS = (
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"BEGIN PRIVATE KEY"),
    re.compile(r"bra_(?:live|test)_[A-Za-z0-9]{16,}"),
)
TEXT_SUFFIXES = (".py", ".txt", ".md", ".toml", ".json", ".cfg")


def inspect(wheel: Path) -> int:
    problems: list[str] = []
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        for name in names:
            low = name.lower()
            for token in FORBIDDEN_NAME_TOKENS:
                if token in low:
                    problems.append(f"forbidden name token {token!r} in {name}")
            if low.endswith(".pth"):
                problems.append(f"forbidden .pth file {name}")
        if not any(name.endswith("strelton/py.typed") for name in names):
            problems.append("missing py.typed marker")
        for name in names:
            if name.endswith(TEXT_SUFFIXES):
                data = archive.read(name).decode("utf-8", "replace")
                for pattern in SECRET_PATTERNS:
                    if pattern.search(data):
                        problems.append(f"secret pattern {pattern.pattern!r} in {name}")
    print(f"wheel: {wheel.name}")
    print(f"files: {len(names)}")
    for name in sorted(names):
        print(f"  {name}")
    if problems:
        for problem in problems:
            print(f"PROBLEM: {problem}")
        return 1
    print("inspect: ok")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: wheel_audit.py <wheel>", file=sys.stderr)
        return 2
    return inspect(Path(argv[0]))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
