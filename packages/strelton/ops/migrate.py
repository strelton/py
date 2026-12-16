from __future__ import annotations

import difflib
import re
from pathlib import Path
from typing import Any

_IMPORT = re.compile(
    r"(?m)^(?P<indent>[ \t]*)"
    r"(?P<stmt>import sentry_sdk(?: as (?P<alias>[A-Za-z_]\w*))?"
    r"|from sentry_sdk import (?P<names>[^\n]+))"
)
_SKIP_DIRS = {
    ".git",
    ".hg",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    ".venv",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
    "venv",
}
_UNSUPPORTED = (
    "sentry_sdk.integrations",
    "sentry_sdk.profiler",
    "sentry_sdk.metrics",
    "sentry_sdk.crons",
    "sentry_sdk.consts",
)


def _rewrite(source: str) -> tuple[str, list[dict[str, Any]], list[str]]:
    matches: list[dict[str, Any]] = []
    aliases: set[str] = set()

    def _replace(match: re.Match[str]) -> str:
        indent = match.group("indent")
        alias = match.group("alias")
        names = match.group("names")
        if names is not None:
            replacement = f"{indent}from strelton import {names}"
        elif alias:
            aliases.add(alias)
            replacement = f"{indent}import strelton as {alias}"
        else:
            replacement = f"{indent}import strelton"
        return replacement

    rewritten = _IMPORT.sub(_replace, source)
    for alias in aliases:
        rewritten = re.sub(rf"\b{re.escape(alias)}\.", "strelton.", rewritten)
    if "import sentry_sdk" in source and not aliases:
        rewritten = re.sub(r"\bsentry_sdk\.", "strelton.", rewritten)
    for line_number, line in enumerate(source.splitlines(), 1):
        if "sentry_sdk" in line:
            matches.append({"line": line_number, "text": line.strip()})
    unsupported = sorted(token for token in _UNSUPPORTED if token in source)
    return rewritten, matches, unsupported


def run_migration(root: Path | str, *, apply: bool = False) -> dict[str, Any]:
    base = Path(root)
    if not base.exists():
        return {
            "ok": False,
            "error": f"path does not exist: {base}",
            "next": "pass --root with a project directory",
        }
    files: list[dict[str, Any]] = []
    applied: list[str] = []
    for path in sorted(base.rglob("*.py")):
        relative = path.relative_to(base)
        if any(part in _SKIP_DIRS for part in relative.parts):
            continue
        try:
            source = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if "sentry_sdk" not in source:
            continue
        rewritten, matches, unsupported = _rewrite(source)
        entry: dict[str, Any] = {
            "path": relative.as_posix(),
            "matches": matches,
            "unsupported": unsupported,
            "diff": "".join(
                difflib.unified_diff(
                    source.splitlines(keepends=True),
                    rewritten.splitlines(keepends=True),
                    fromfile=str(relative),
                    tofile=str(relative),
                )
            ),
            "applied": False,
        }
        if apply and not unsupported and rewritten != source:
            backup = path.with_name(path.name + ".strelton.bak")
            if not backup.exists():
                backup.write_text(source, encoding="utf-8")
            path.write_text(rewritten, encoding="utf-8")
            entry["applied"] = True
            entry["backup"] = backup.relative_to(base).as_posix()
            applied.append(relative.as_posix())
        files.append(entry)
    unsupported_files = [entry["path"] for entry in files if entry["unsupported"]]
    return {
        "ok": not unsupported_files,
        "mode": "apply" if apply else "preview",
        "root": str(base),
        "files": files,
        "applied": applied,
        "unsupported_files": unsupported_files,
    }


__all__ = ["run_migration"]
