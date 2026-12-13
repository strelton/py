# COMPAT — Interpreter, OS and Library Matrix

Generated and kept current as drills run. An entry is `proven` only when a drill actually executed on that interpreter.

## Interpreter matrix

| Interpreter | Version | Installed | Drilled | Status |
|---|---|---|---|---|
| CPython | 3.13.15 | yes | no | available |
| CPython | 3.12.x | no (uv) | no | downloadable |
| CPython | 3.11.x | no (uv) | no | downloadable |
| CPython | 3.10.x | no (uv) | no | downloadable |
| CPython | 3.9.x | no (uv) | no | downloadable |
| CPython free-threaded | 3.13/3.14 | no (uv) | no | downloadable |
| PyPy | 3.9–3.12 | no (uv) | no | downloadable (tier 2) |

## OS

| OS | Arch | Status |
|---|---|---|
| Linux (sandbox) | x86_64 | available |

## Notes

Workbook DEC-P3 recommends a Python 3.9 floor for the first stable line; confirm with owner (Q-P2). Dev tooling (mypy) requires 3.10+, so 3.9 compatibility is enforced by ruff's py39 target and interpreter drills, not mypy. This table is replaced by generated output once the drill-kit (P-006) exists.
