import json
import os
import sys
from typing import Any, Optional

import strelton
from strelton.reloader import detect_reloader

KEY = "bra_test_" + "r" * 24
DSN = f"http://{KEY}@127.0.0.1:9/reloader"


def main() -> int:
    checks = {
        "none": detect_reloader({}, ["python", "app.py"]).should_init,
        "django_parent": _matches(
            detect_reloader(
                {"DJANGO_SETTINGS_MODULE": "project.settings"},
                ["python", "manage.py", "runserver"],
            ),
            "django",
            "parent",
            False,
        ),
        "django_child": _matches(
            detect_reloader({"RUN_MAIN": "true"}),
            "django",
            "child",
            True,
        ),
        "django_noreload": _matches(
            detect_reloader(
                {"DJANGO_SETTINGS_MODULE": "project.settings"},
                ["python", "manage.py", "runserver", "--noreload"],
            ),
            "none",
            "none",
            True,
        ),
        "flask_parent": _matches(
            detect_reloader({"FLASK_DEBUG": "1"}, ["flask", "run"]),
            "flask",
            "parent",
            False,
        ),
        "flask_child": _matches(
            detect_reloader({"WERKZEUG_RUN_MAIN": "true"}),
            "flask",
            "child",
            True,
        ),
        "flask_fd": _matches(
            detect_reloader({"WERKZEUG_SERVER_FD": "7"}),
            "flask",
            "child",
            True,
        ),
        "uvicorn_parent": _matches(
            detect_reloader(
                {},
                ["uvicorn", "app:app", "--reload"],
                multiprocessing_child=False,
            ),
            "uvicorn",
            "parent",
            False,
        ),
        "uvicorn_child": _matches(
            detect_reloader(
                {},
                ["uvicorn", "app:app", "--reload"],
                multiprocessing_child=True,
            ),
            "uvicorn",
            "child",
            True,
        ),
        "uvicorn_no_reload": detect_reloader(
            {}, ["uvicorn", "app:app"]
        ).should_init,
    }

    saved_env = _save_env(("RUN_MAIN", "DJANGO_SETTINGS_MODULE"))
    saved_argv = sys.argv
    try:
        sys.argv = ["manage.py", "runserver"]
        os.environ["DJANGO_SETTINGS_MODULE"] = "project.settings"
        os.environ.pop("RUN_MAIN", None)
        parent_init = strelton.init(dsn=DSN, dry_run=True, mode="inline")
        parent_state = strelton.get_init_diagnostics()
        checks["facade_parent_skip"] = (
            parent_init is False
            and parent_state["initialized"] is False
            and parent_state["reloader"]["role"] == "parent"
        )

        os.environ["RUN_MAIN"] = "true"
        child_init = strelton.init(dsn=DSN, dry_run=True, mode="inline")
        child_state = strelton.get_init_diagnostics()
        checks["facade_child_init"] = (
            child_init is True
            and child_state["initialized"] is True
            and child_state["reloader"]["role"] == "child"
        )
        strelton.close()

        sys.argv = ["app.py"]
        os.environ.pop("RUN_MAIN", None)
        os.environ.pop("DJANGO_SETTINGS_MODULE", None)
        first = strelton.init(dsn=DSN, dry_run=True, mode="inline")
        second = strelton.init(dsn=DSN, dry_run=True, mode="inline")
        duplicate_state = strelton.get_init_diagnostics()
        checks["duplicate_detected"] = (
            first is True
            and second is True
            and duplicate_state["duplicates"] >= 1
            and duplicate_state["attempts"] >= 2
            and duplicate_state["initialized"] is True
        )
        strelton.close()
        checks["closed"] = strelton.get_init_diagnostics()["initialized"] is False
    finally:
        sys.argv = saved_argv
        _restore_env(saved_env)

    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _matches(
    state: Any,
    kind: str,
    role: str,
    should_init: bool,
) -> bool:
    return (
        state.kind == kind
        and state.role == role
        and state.should_init is should_init
    )


def _save_env(keys: tuple[str, ...]) -> dict[str, Optional[str]]:
    return {key: os.environ.get(key) for key in keys}


def _restore_env(values: dict[str, Optional[str]]) -> None:
    for key, value in values.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value


if __name__ == "__main__":
    raise SystemExit(main())
