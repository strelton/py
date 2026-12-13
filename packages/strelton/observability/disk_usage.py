from __future__ import annotations

import os
import shutil
from collections.abc import Iterable
from pathlib import Path
from typing import Any


def path_usage(
    path: str | Path,
    *,
    max_entries: int = 10000,
    follow_symlinks: bool = False,
) -> dict[str, Any]:
    root = Path(path)
    result: dict[str, Any] = {
        "path": root.name or str(root),
        "exists": root.exists(),
        "bytes": 0,
        "files": 0,
        "directories": 0,
        "symlinks": 0,
        "errors": 0,
        "truncated": False,
    }
    if not result["exists"]:
        return result
    try:
        disk = shutil.disk_usage(root)
    except OSError:
        disk = None
    if disk is not None:
        result["free_bytes"] = disk.free
        result["device_bytes"] = disk.total
        result["percent_used"] = round(
            (disk.used / disk.total) * 100.0, 3
        ) if disk.total else 0.0
    stack = [root]
    seen = 0
    while stack:
        current = stack.pop()
        try:
            entries = list(os.scandir(current))
        except OSError:
            result["errors"] += 1
            continue
        for entry in entries:
            if seen >= max_entries:
                result["truncated"] = True
                return result
            seen += 1
            try:
                if entry.is_symlink() and not follow_symlinks:
                    result["symlinks"] += 1
                elif entry.is_dir(follow_symlinks=follow_symlinks):
                    result["directories"] += 1
                    stack.append(Path(entry.path))
                elif entry.is_file(follow_symlinks=follow_symlinks):
                    result["files"] += 1
                    result["bytes"] += entry.stat(
                        follow_symlinks=follow_symlinks
                    ).st_size
            except OSError:
                result["errors"] += 1
    return result


def usage_many(
    paths: Iterable[str | Path],
    *,
    max_entries: int = 10000,
    follow_symlinks: bool = False,
) -> list[dict[str, Any]]:
    return [
        path_usage(path, max_entries=max_entries, follow_symlinks=follow_symlinks)
        for path in paths
    ]


__all__ = ["path_usage", "usage_many"]
