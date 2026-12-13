# Baseline — Interpreters and Tooling

Captured: 2026-12-13 (sandbox).

## Installed now

| Interpreter | Path | Version | Notes |
|---|---|---|---|
| CPython | `/usr/local/bin/python3.13` | 3.13.15 | `python3` and `python` symlink here |
| pip | — | 26.2.2 | `python3 -m pip` |
| uv | `/usr/bin/uv` | 0.13.7 | can provision interpreters |

Commands:

```
$ python3 --version
Python 3.13.15
$ uv --version
uv 0.13.7 (x86_64-unknown-linux-musl)
$ python3 -m pip --version
pip 26.2.2 from /usr/local/lib/python3.13/site-packages/pip (python 3.13)
```

## Provisionable with uv (network required)

`uv python list` shows downloads available for:

- CPython 3.8.20, 3.9.25, 3.10.22, 3.11.18, 3.12.16, 3.13.18, 3.14.10, 3.15.2, 3.16.0a1
- Free-threaded builds: 3.13.18, 3.14.10, 3.15.2, 3.16.0a1 (`+freethreaded`)
- PyPy 3.8.16 .. 3.12.15
- GraalPy 3.8.5 .. 3.13.0

## Not available

- No `pyenv`, no `conda`.
- No free-threaded interpreter installed yet (downloadable via uv).
- No GPU, no external database, no real web server launcher preinstalled.

## Implication

The interpreter matrix in the workbook is achievable through `uv python install`. Free-threaded and old-version drills require downloading interpreters; mark them PARTIAL until the download and drill actually run. This file will be superseded by generated `../COMPAT.md` as drills execute.
