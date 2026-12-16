"""Generate and verify README integration claims against real test evidence."""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
CLAIMS = ROOT / "CLAIMS.md"
LAST_GREEN = "2026-12-13"
STATUSES = {"VERIFIED", "EXPERIMENTAL", "UNTESTED"}
BLOCK_START = "<!-- claims:start -->"
BLOCK_END = "<!-- claims:end -->"


@dataclass(frozen=True)
class Claim:
    name: str
    status: str
    tests: tuple[str, ...]
    versions: str


FRAMEWORK_CLAIMS = (
    Claim(
        "Django",
        "VERIFIED",
        ("tests/test_framework_error_conformance.py::test_django_native_signal",),
        "Python 3.13; latest Django",
    ),
    Claim(
        "Flask",
        "VERIFIED",
        ("tests/test_framework_error_conformance.py::test_flask_native_signal",),
        "Python 3.13; latest Flask",
    ),
    Claim(
        "FastAPI",
        "VERIFIED",
        ("tests/test_framework_error_conformance.py::test_fastapi_middleware",),
        "Python 3.13; latest FastAPI",
    ),
    Claim(
        "Starlette",
        "VERIFIED",
        ("tests/test_framework_error_conformance.py::test_starlette_middleware",),
        "Python 3.13; latest Starlette",
    ),
    Claim(
        "Bottle",
        "VERIFIED",
        ("tests/test_framework_error_conformance.py::test_bottle_plugin",),
        "Python 3.13; latest Bottle",
    ),
    Claim(
        "Falcon",
        "VERIFIED",
        ("tests/test_framework_error_conformance.py::test_falcon_error_handler",),
        "Python 3.13; latest Falcon",
    ),
    Claim(
        "Quart",
        "VERIFIED",
        ("tests/test_framework_error_conformance.py::test_quart_signal",),
        "Python 3.13; latest Quart",
    ),
    Claim(
        "Litestar",
        "VERIFIED",
        ("tests/test_framework_error_conformance.py::test_litestar_after_exception",),
        "Python 3.13; latest Litestar",
    ),
    Claim(
        "aiohttp",
        "VERIFIED",
        (
            "tests/test_framework_error_conformance.py"
            "::test_aiohttp_middleware_skips_expected_http",
        ),
        "Python 3.13; latest aiohttp",
    ),
    Claim(
        "Tornado",
        "VERIFIED",
        ("tests/test_framework_error_conformance.py::test_tornado_native_hook",),
        "Python 3.13; latest Tornado",
    ),
    Claim(
        "BlackSheep",
        "VERIFIED",
        ("tests/test_framework_error_conformance.py::test_blacksheep_exception_handler",),
        "Python 3.13; latest BlackSheep",
    ),
    Claim(
        "Sanic",
        "VERIFIED",
        ("tests/test_framework_error_conformance.py::test_sanic_exception_handler",),
        "Python 3.13; latest Sanic",
    ),
    Claim(
        "ASGI middleware",
        "VERIFIED",
        ("tests/test_phase1_integrations.py::test_asgi_route_websocket_and_lifespan",),
        "Python 3.13",
    ),
    Claim(
        "WSGI middleware",
        "VERIFIED",
        ("tests/test_phase1_integrations.py::test_wsgi_correlation_route_and_slow",),
        "Python 3.13",
    ),
    Claim(
        "Pyramid",
        "EXPERIMENTAL",
        (),
        "generic middleware only",
    ),
    Claim("CherryPy", "EXPERIMENTAL", (), "generic middleware only"),
    Claim("Robyn", "EXPERIMENTAL", (), "generic middleware only"),
    Claim("Reflex", "EXPERIMENTAL", (), "generic middleware only"),
    Claim("Hug", "EXPERIMENTAL", (), "generic middleware only"),
    Claim(
        "Celery",
        "EXPERIMENTAL",
        (),
        "manual instrumentation only",
    ),
    Claim("APScheduler", "EXPERIMENTAL", (), "manual instrumentation only"),
    Claim("RQ", "EXPERIMENTAL", (), "manual instrumentation only"),
    Claim("Dramatiq", "EXPERIMENTAL", (), "manual instrumentation only"),
    Claim("Huey", "EXPERIMENTAL", (), "manual instrumentation only"),
    Claim("ARQ", "EXPERIMENTAL", (), "manual instrumentation only"),
    Claim("Kafka", "EXPERIMENTAL", (), "manual instrumentation only"),
    Claim("RabbitMQ", "EXPERIMENTAL", (), "manual instrumentation only"),
    Claim(
        "SQLite",
        "VERIFIED",
        ("tests/test_phase1_integrations.py::test_sqlite_and_search_proxies",),
        "Python 3.13; stdlib sqlite3",
    ),
    Claim("SQLAlchemy", "EXPERIMENTAL", (), "manual engine instrumentation"),
    Claim("DB-API", "EXPERIMENTAL", (), "manual instrumentation"),
    Claim("psycopg", "EXPERIMENTAL", (), "manual instrumentation"),
    Claim("PyMySQL", "EXPERIMENTAL", (), "manual instrumentation"),
    Claim("asyncpg", "EXPERIMENTAL", (), "manual instrumentation"),
    Claim("Django ORM", "EXPERIMENTAL", (), "manual instrumentation"),
    Claim("pymongo", "EXPERIMENTAL", (), "manual instrumentation"),
    Claim("Redis", "EXPERIMENTAL", (), "manual instrumentation"),
    Claim("AWS Lambda", "EXPERIMENTAL", (), "handler wrapper"),
    Claim("Azure Functions", "EXPERIMENTAL", (), "handler wrapper"),
    Claim(
        "AI/ML telemetry",
        "VERIFIED",
        (
            "tests/test_ai_instrumentation.py",
            "tests/test_agent_frameworks_real.py",
        ),
        "Python 3.13; latest providers",
    ),
    Claim(
        "Plotting",
        "VERIFIED",
        ("tests/test_matplotlib_integration.py",),
        "Python 3.13; latest Matplotlib",
    ),
    Claim(
        "Operations CLI",
        "VERIFIED",
        ("tests/test_public_api.py::test_cli_help",),
        "Python 3.13",
    ),
)


def _target_path(target: str) -> tuple[Path, str | None]:
    file_part, _, node = target.partition("::")
    return ROOT / file_part, node or None


def _validate_claim(claim: Claim) -> list[str]:
    errors: list[str] = []
    if claim.status not in STATUSES:
        errors.append(f"{claim.name}: unknown status {claim.status!r}")
    if claim.status == "VERIFIED" and not claim.tests:
        errors.append(f"{claim.name}: VERIFIED claims need a real test")
    for target in claim.tests:
        path, node = _target_path(target)
        if not path.is_file():
            errors.append(f"{claim.name}: missing test file {target}")
            continue
        if node is not None:
            source = path.read_text(encoding="utf-8")
            if not re.search(rf"^(?:async )?def {re.escape(node)}\b", source, re.M):
                errors.append(f"{claim.name}: missing test function {target}")
    return errors


def _row(claim: Claim) -> str:
    evidence = ", ".join(f"`{target}`" for target in claim.tests) or "none"
    return f"| {claim.name} | {claim.status} | {evidence} | {claim.versions} |"


def render_block() -> str:
    lines = [
        BLOCK_START,
        "| Integration | Status | Test evidence | Versions tested |",
        "|---|---|---|---|",
    ]
    lines.extend(_row(claim) for claim in FRAMEWORK_CLAIMS)
    lines.append(BLOCK_END)
    return "\n".join(lines)


def render_claims_md() -> str:
    lines = [
        "# Claims",
        "",
        "Generated by `python tools/claims.py --write`. Do not edit by hand.",
        "",
        f"Last green run: {LAST_GREEN}.",
        "",
        "`VERIFIED` means a real-library test exercises the integration.",
        "`EXPERIMENTAL` means the adapter exists but has no real-library conformance test.",
        "`UNTESTED` means there is no adapter test at all.",
        "",
        "| Integration | Status | Test evidence | Versions tested |",
        "|---|---|---|---|",
    ]
    lines.extend(_row(claim) for claim in FRAMEWORK_CLAIMS)
    return "\n".join(lines) + "\n"


def _readme_with_block() -> str:
    text = README.read_text(encoding="utf-8")
    start = text.find(BLOCK_START)
    end = text.find(BLOCK_END)
    if start < 0 or end < start:
        raise SystemExit(f"{README} is missing the claims block")
    return text[:start] + render_block() + text[end + len(BLOCK_END) :]


def write() -> None:
    CLAIMS.write_text(render_claims_md(), encoding="utf-8")
    README.write_text(_readme_with_block(), encoding="utf-8")
    package_readme = ROOT / "packages" / "strelton" / "README.md"
    package_readme.write_text(README.read_text(encoding="utf-8"), encoding="utf-8")


def check() -> int:
    errors: list[str] = []
    for claim in FRAMEWORK_CLAIMS:
        errors.extend(_validate_claim(claim))
    if not CLAIMS.is_file():
        errors.append("CLAIMS.md is missing; run python tools/claims.py --write")
    elif CLAIMS.read_text(encoding="utf-8") != render_claims_md():
        errors.append("CLAIMS.md is stale; run python tools/claims.py --write")
    if BLOCK_START not in README.read_text(encoding="utf-8"):
        errors.append("README.md is missing the generated claims block")
    elif _readme_with_block() != README.read_text(encoding="utf-8"):
        errors.append("README.md claims block is stale; run python tools/claims.py --write")
    package_readme = ROOT / "packages" / "strelton" / "README.md"
    if package_readme.read_text(encoding="utf-8") != README.read_text(encoding="utf-8"):
        errors.append("packages/strelton/README.md must match README.md")
    if errors:
        for error in errors:
            print(f"error: {error}")
        return 1
    print(f"claims ok: {len(FRAMEWORK_CLAIMS)} integrations checked")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="rewrite CLAIMS.md and README")
    parser.add_argument("--check", action="store_true", help="verify generated files are current")
    args = parser.parse_args()
    if args.write:
        write()
        print("claims written")
        return 0
    return check()


if __name__ == "__main__":
    raise SystemExit(main())
