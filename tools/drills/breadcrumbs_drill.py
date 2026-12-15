import json
import logging
import os
import tempfile
from pathlib import Path
from typing import Any

from ingest.simulator import IngestServer

import strelton
from strelton.breadcrumbs import (
    add_breadcrumb,
    clear_breadcrumbs,
    configure_breadcrumbs,
    get_breadcrumbs,
    record_db,
    record_http,
)
from strelton.environment import detect
from strelton.logging_bridge import install_logging, uninstall_logging
from strelton.observability import logging_bridge
from strelton.redaction import Redactor

KEY = "bra_test_" + "f" * 24


def main() -> int:
    checks: dict[str, bool] = {}
    clear_breadcrumbs()
    configure_breadcrumbs(max_items=10, redactor=Redactor())
    checks["manual"] = add_breadcrumb(
        "manual",
        "checkout started",
        data={"token": "ghp_" + "a" * 30, "safe": 1},
    )
    snapshot = get_breadcrumbs()
    checks["redacted"] = (
        len(snapshot) == 1
        and snapshot[0]["category"] == "manual"
        and snapshot[0]["data"]["safe"] == 1
        and "ghp_" not in json.dumps(snapshot)
    )
    checks["bad_message"] = add_breadcrumb("manual", object())
    clear_breadcrumbs()
    configure_breadcrumbs(max_items=3)
    for index in range(5):
        add_breadcrumb("ring", f"m{index}")
    ring = get_breadcrumbs()
    checks["ring"] = len(ring) == 3 and ring[0]["message"] == "m2"

    clear_breadcrumbs()
    add_breadcrumb("ordered", "later", timestamp=200.0)
    add_breadcrumb("ordered", "earlier", timestamp=100.0)
    ordered = get_breadcrumbs()
    checks["ordered"] = [item["message"] for item in ordered] == [
        "earlier",
        "later",
    ]

    configure_breadcrumbs(max_items=10, redactor=Redactor(), logging=True)
    handler = install_logging(level=logging.DEBUG)
    checks["install"] = handler is install_logging(level=logging.DEBUG)
    logger = logging.getLogger("breadcrumb-app")
    logger.setLevel(logging.DEBUG)
    logger.warning("user password=hunter2")
    logs = [item for item in get_breadcrumbs() if item["category"] == "log"]
    checks["logging"] = len(logs) == 1 and "hunter2" not in json.dumps(logs)

    record = logging.LogRecord(
        "breadcrumb-app", logging.WARNING, __file__, 1, "nested", None, None
    )
    logging_bridge._LOCAL.active = True
    try:
        handler.emit(record)
    finally:
        logging_bridge._LOCAL.active = False
    logs = [item for item in get_breadcrumbs() if item["category"] == "log"]
    checks["recursion_guard"] = len(logs) == 1

    logging.getLogger("strelton.internal").warning("sdk log")
    logs = [item for item in get_breadcrumbs() if item["category"] == "log"]
    checks["sdk_log_skipped"] = len(logs) == 1
    uninstall_logging(handler)
    logger.warning("after uninstall")
    logs = [item for item in get_breadcrumbs() if item["category"] == "log"]
    checks["uninstall"] = len(logs) == 1

    record_http("get", "https://example.test/path?token=secret", 200)
    record_db("SELECT", "users", 1.5)
    categories = {item["category"] for item in get_breadcrumbs()}
    checks["http"] = "http" in categories
    checks["db"] = "db" in categories

    checks["explicit"] = _explicit_detection()
    checks["platform"] = _platform_detection()
    checks["git"] = _git_detection()
    checks["config_sources"] = _config_sources()

    server = IngestServer().start()
    events: list[dict[str, Any]] = []
    saved = {
        key: os.environ.get(key)
        for key in (
            "STRELTON_ENVIRONMENT",
            "STRELTON_RELEASE",
            "ENVIRONMENT",
            "VERCEL_ENV",
            "VERCEL_GIT_COMMIT_SHA",
        )
    }
    try:
        for key in ("STRELTON_ENVIRONMENT", "STRELTON_RELEASE", "ENVIRONMENT"):
            os.environ.pop(key, None)
        os.environ["VERCEL_ENV"] = "preview"
        os.environ["VERCEL_GIT_COMMIT_SHA"] = "b" * 40
        dsn = f"http://{KEY}@127.0.0.1:{server.port}/demo"
        initialized = strelton.init(dsn=dsn, mode="inline", handler=events.append)
        strelton.add_breadcrumb("manual", "facade step")
        logging.getLogger("facade-app").warning("facade log")
        strelton.capture_message("facade event")
        strelton.capture_event(
            {"type": "message", "message": "explicit none", "breadcrumbs": None}
        )
        strelton.flush(2.0)
        event = next(
            item for item in events if item.get("message") == "facade event"
        )
        explicit_none = next(
            item for item in events if item.get("message") == "explicit none"
        )
        breadcrumbs = event.get("breadcrumbs", [])
        explicit_breadcrumbs = explicit_none.get("breadcrumbs")
        checks["explicit_none"] = isinstance(explicit_breadcrumbs, list) and {
            item.get("category") for item in explicit_breadcrumbs
        } >= {"manual", "log"}
        checks["facade_init"] = initialized is True
        checks["facade_breadcrumbs"] = {item["category"] for item in breadcrumbs} >= {
            "manual",
            "log",
        }
        checks["facade_release"] = event.get("release") == "b" * 40
        checks["facade_environment"] = event.get("environment") == "preview"
        strelton.close()
        checks["close_clears"] = get_breadcrumbs() == ()
        logger.warning("after close")
        checks["close_uninstalls"] = get_breadcrumbs() == ()
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        server.stop()

    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _explicit_detection() -> bool:
    result = detect({"STRELTON_RELEASE": "1.2.3", "STRELTON_ENVIRONMENT": "staging"})
    return (
        result.release == "1.2.3"
        and result.release_source == "env:STRELTON_RELEASE"
        and result.environment == "staging"
        and result.environment_source == "env:STRELTON_ENVIRONMENT"
    )


def _platform_detection() -> bool:
    vercel = detect({"VERCEL_GIT_COMMIT_SHA": "a" * 40, "VERCEL_ENV": "preview"})
    ci = detect({"GITHUB_SHA": "c" * 40, "CI": "true"})
    netlify = detect({"NETLIFY_CONTEXT": "deploy-preview"})
    test = detect({"PYTEST_CURRENT_TEST": "x"})
    heroku = detect(
        {
            "HEROKU_BUILD_COMMIT": "b" * 40,
            "HEROKU_SLUG_COMMIT": "c" * 40,
            "SOURCE_VERSION": "d" * 40,
        }
    )
    return (
        vercel.release == "a" * 40
        and vercel.release_source == "env:VERCEL_GIT_COMMIT_SHA"
        and vercel.environment == "preview"
        and ci.environment == "ci"
        and netlify.environment == "preview"
        and test.environment == "test"
        and heroku.release == "b" * 40
        and heroku.release_source == "env:HEROKU_BUILD_COMMIT"
    )


def _git_detection() -> bool:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        dotgit = root / ".git"
        (dotgit / "refs" / "heads").mkdir(parents=True)
        (dotgit / "HEAD").write_text("ref: refs/heads/main\n")
        (dotgit / "refs" / "heads" / "main").write_text("d" * 40 + "\n")
        direct = detect({}, cwd=directory)
        (dotgit / "refs" / "heads" / "main").unlink()
        (dotgit / "HEAD").write_text("ref: refs/heads/release\n")
        (dotgit / "packed-refs").write_text(f"# pack-refs\n{'e' * 40} refs/heads/release\n")
        packed = detect({}, cwd=directory)
        (root / "GIT_COMMIT").write_text("f" * 40 + "\n")
        file_commit = detect({}, cwd=directory)
        return (
            direct.release == "d" * 40
            and direct.release_source == "git:HEAD"
            and packed.release == "e" * 40
            and file_commit.release == "f" * 40
        )


def _config_sources() -> bool:
    from strelton.config import Config

    config = Config.from_environment(
        {"VERCEL_GIT_COMMIT_SHA": "a" * 40, "VERCEL_ENV": "preview"}
    )
    return (
        config.release == "a" * 40
        and config.release_source == "env:VERCEL_GIT_COMMIT_SHA"
        and config.environment == "preview"
        and config.environment_source == "env:VERCEL_ENV"
    )


if __name__ == "__main__":
    raise SystemExit(main())
