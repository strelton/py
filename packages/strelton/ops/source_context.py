from __future__ import annotations

import linecache
import os
import sysconfig
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from strelton.core.redaction import redact
from strelton.core.safe_value import SafeValuePolicy, sanitize


@dataclass(frozen=True)
class LocalsPolicy:
    enabled: bool = False
    allowlist: tuple[str, ...] = ()
    max_variables: int = 20
    max_string: int = 256
    max_depth: int = 4


@dataclass(frozen=True)
class SourceContextPolicy:
    enabled: bool = False
    context_lines: int = 3
    max_lines: int = 7
    max_line_length: int = 240


@dataclass(frozen=True)
class BundleResult:
    path: Path
    files: tuple[str, ...]
    bytes_written: int


def capture_locals(
    frame: Any,
    policy: Optional[LocalsPolicy] = None,
) -> dict[str, Any]:
    active = policy or LocalsPolicy()
    if not active.enabled or not active.allowlist:
        return {}
    if _is_library_frame(frame):
        return {}
    values: dict[str, Any] = {}
    local_vars = frame.f_locals
    for name in active.allowlist[: active.max_variables]:
        if name not in local_vars:
            continue
        value = sanitize(
            local_vars[name],
            SafeValuePolicy(
                max_depth=active.max_depth,
                max_items=50,
                max_total=200,
                max_string=active.max_string,
            ),
        )
        values[name] = redact(value)
    return values


def capture_source_context(
    frame: Any,
    policy: Optional[SourceContextPolicy] = None,
) -> dict[str, Any]:
    active = policy or SourceContextPolicy()
    if not active.enabled or _is_library_frame(frame):
        return {}
    filename = frame.f_code.co_filename
    if not filename or filename.startswith("<"):
        return {}
    lines = linecache.getlines(filename)
    if not lines:
        return {}
    try:
        lineno = max(1, int(frame.f_lineno))
    except (TypeError, ValueError):
        lineno = 1
    start = max(1, lineno - active.context_lines)
    end = min(len(lines), lineno + active.context_lines)
    selected: list[dict[str, Any]] = []
    for number in range(start, end + 1):
        if len(selected) >= active.max_lines:
            break
        text = lines[number - 1].rstrip("\n")[: active.max_line_length]
        selected.append({"number": number, "text": redact(text)})
    return {
        "filename": filename,
        "lineno": lineno,
        "function": frame.f_code.co_name,
        "lines": selected,
    }


def capture_frame_context(
    frame: Any,
    *,
    locals_policy: Optional[LocalsPolicy] = None,
    source_policy: Optional[SourceContextPolicy] = None,
) -> dict[str, Any]:
    result: dict[str, Any] = {}
    local_values = capture_locals(frame, locals_policy)
    if local_values:
        result["locals"] = local_values
    source = capture_source_context(frame, source_policy)
    if source:
        result["source"] = source
    return result


def create_source_bundle(
    paths: list[Path],
    output: Path,
    *,
    max_files: int = 500,
    max_file_bytes: int = 1024 * 1024,
    max_total_bytes: int = 16 * 1024 * 1024,
) -> BundleResult:
    output = Path(output)
    parent = output.parent
    created = not parent.exists()
    parent.mkdir(parents=True, exist_ok=True)
    if created:
        os.chmod(parent, 0o700)
    files: list[str] = []
    total = 0
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for path in paths:
            root = Path(path)
            candidates = [root] if root.is_file() else sorted(root.rglob("*.py"))
            for candidate in candidates:
                if len(files) >= max_files:
                    break
                if candidate.is_symlink() or not candidate.is_file():
                    continue
                if any(
                    part in {".venv", "venv", "node_modules", "__pycache__"}
                    or part.startswith(".")
                    for part in candidate.parts
                ):
                    continue
                try:
                    size = candidate.stat().st_size
                except OSError:
                    continue
                if size > max_file_bytes or total + size > max_total_bytes:
                    continue
                try:
                    data = candidate.read_bytes()
                except OSError:
                    continue
                arcname = _arcname(candidate, root)
                bundle.writestr(arcname, data)
                files.append(arcname)
                total += len(data)
    os.chmod(output, 0o600)
    return BundleResult(output, tuple(files), total)


def _arcname(path: Path, root: Path) -> str:
    if root.is_file():
        return path.name
    try:
        return str(path.relative_to(root))
    except ValueError:
        return path.name


def _is_library_frame(frame: Any) -> bool:
    filename = str(getattr(frame.f_code, "co_filename", ""))
    if not filename:
        return True
    parts = Path(filename).parts
    if "site-packages" in parts or "dist-packages" in parts:
        return True
    stdlib = sysconfig.get_paths().get("stdlib", "")
    return bool(stdlib) and filename.startswith(stdlib + os.sep)


__all__ = [
    "BundleResult",
    "LocalsPolicy",
    "SourceContextPolicy",
    "capture_frame_context",
    "capture_locals",
    "capture_source_context",
    "create_source_bundle",
]
