import contextlib
import io
import json
import tempfile
from pathlib import Path

from strelton import cli
from strelton.wizard import (
    FRAMEWORKS,
    WizardError,
    detect_project,
    plan_wizard,
    undo_last,
    undo_plan,
    verify_plan,
)


def main() -> int:
    checks: dict[str, bool] = {}
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "requirements.txt").write_text(
            "django\nflask\nfastapi\ncelery\n",
            encoding="utf-8",
        )
        detection = detect_project(str(root))
        checks["detect"] = (
            detection.frameworks == ["django", "flask", "fastapi", "celery"]
            and "requirements.txt" in detection.files
        )
        checks["unknown"] = _raises(lambda: plan_wizard("unknown", str(root)))

        for framework in FRAMEWORKS:
            project = root / framework
            project.mkdir()
            if framework == "flask":
                (project / "app.py").write_text(
                    "from flask import Flask\n\napp = Flask(__name__)\n",
                    encoding="utf-8",
                )
            plan = plan_wizard(framework, str(project))
            checks[f"preview_{framework}"] = (
                "strelton:wizard" in plan.preview()
                and plan.framework == framework
            )
            applied = plan.apply()
            checks[f"apply_{framework}"] = (
                len(applied) == 1
                and (project / applied[0]).is_file()
                and verify_plan(plan)["ok"] is True
            )
            undo_plan(plan)
            target = project / applied[0]
            if framework == "flask":
                undone = target.exists() and target.read_text(
                    encoding="utf-8"
                ) == "from flask import Flask\n\napp = Flask(__name__)\n"
            else:
                undone = not target.exists()
            checks[f"undo_{framework}"] = (
                verify_plan(plan)["ok"] is False and undone
            )

        existing = root / "existing"
        existing.mkdir()
        (existing / "app.py").write_text(
            "from flask import Flask\n\napp = Flask(__name__)\n",
            encoding="utf-8",
        )
        plan = plan_wizard("flask", str(existing))
        plan.apply()
        checks["existing"] = "strelton:wizard" in (
            existing / "app.py"
        ).read_text(encoding="utf-8")
        restored = undo_last(str(existing))
        checks["undo_last"] = (
            restored == ["app.py"]
            and (existing / "app.py").read_text(encoding="utf-8")
            == "from flask import Flask\n\napp = Flask(__name__)\n"
        )

        changed = root / "changed"
        changed.mkdir()
        (changed / "main.py").write_text(
            "from fastapi import FastAPI\n\napp = FastAPI()\n",
            encoding="utf-8",
        )
        plan = plan_wizard("fastapi", str(changed))
        (changed / "main.py").write_text(
            "from fastapi import FastAPI\n\napp = FastAPI()\n# changed\n",
            encoding="utf-8",
        )
        checks["conflict"] = _raises(plan.apply)

        cli_project = root / "cli"
        cli_project.mkdir()
        (cli_project / "requirements.txt").write_text(
            "django\n", encoding="utf-8"
        )
        detect_payload = _cli(
            ["--json", "wizard", "detect", "--root", str(cli_project)]
        )
        checks["cli_detect"] = detect_payload["detection"]["frameworks"] == [
            "django"
        ]
        plan_payload = _cli(
            [
                "--json",
                "wizard",
                "plan",
                "--framework",
                "django",
                "--root",
                str(cli_project),
            ]
        )
        checks["cli_plan"] = "strelton:wizard" in plan_payload["preview"]
        apply_payload = _cli(
            [
                "--json",
                "wizard",
                "apply",
                "--framework",
                "django",
                "--root",
                str(cli_project),
            ]
        )
        checks["cli_apply"] = (
            apply_payload["applied"] == ["strelton_bootstrap.py"]
            and (cli_project / "strelton_bootstrap.py").is_file()
        )
        undo_payload = _cli(["--json", "wizard", "undo", "--root", str(cli_project)])
        checks["cli_undo"] = (
            undo_payload["restored"] == ["strelton_bootstrap.py"]
            and not (cli_project / "strelton_bootstrap.py").exists()
        )

    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _cli(argv) -> dict:
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        code = cli.main(argv)
    if code != 0:
        raise RuntimeError(f"cli failed with {code}")
    return json.loads(output.getvalue())


def _raises(function) -> bool:
    try:
        function()
    except WizardError:
        return True
    return False


if __name__ == "__main__":
    raise SystemExit(main())
