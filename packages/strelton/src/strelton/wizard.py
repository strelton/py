import difflib
import json
import re
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

FRAMEWORKS = ("django", "flask", "fastapi", "celery", "lambda")

_MARKER = "# strelton:wizard"
_GENERIC_SNIPPET = "import strelton\n\nstrelton.init()\n"
_SNIPPETS = {
    "django": (
        "import strelton\n"
        "from strelton.web import wsgi_middleware\n\n"
        "strelton.init()\n"
        "application = wsgi_middleware(\n"
        "    application,\n"
        "    handler=strelton.capture_event,\n"
        "    framework=\"django\",\n"
        ")\n"
    ),
    "flask": (
        "import strelton\n"
        "from strelton.web import wsgi_middleware\n\n"
        "strelton.init()\n"
        "app.wsgi_app = wsgi_middleware(\n"
        "    app.wsgi_app,\n"
        "    handler=strelton.capture_event,\n"
        "    framework=\"flask\",\n"
        ")\n"
    ),
    "fastapi": (
        "import strelton\n"
        "from strelton.web import asgi_middleware\n\n"
        "strelton.init()\n"
        "app = asgi_middleware(\n"
        "    app,\n"
        "    handler=strelton.capture_event,\n"
        "    framework=\"fastapi\",\n"
        ")\n"
    ),
    "celery": (
        "import strelton\n"
        "from celery.signals import task_failure\n\n"
        "strelton.init()\n\n"
        "@task_failure.connect\n"
        "def _strelton_task_failure(sender=None, exception=None, **kwargs):\n"
        "    if exception is not None:\n"
        "        strelton.capture_exception(exception)\n"
    ),
    "lambda": (
        "import strelton\n"
        "from strelton.serverless import lambda_handler as _strelton_lambda_handler\n\n"
        "strelton.init()\n"
        "lambda_handler = _strelton_lambda_handler(lambda_handler)\n"
    ),
}
_JS_MARKERS = {
    "package.json",
    "vite.config.js",
    "vite.config.ts",
    "next.config.js",
    "next.config.mjs",
    "nuxt.config.js",
    "nuxt.config.ts",
    "svelte.config.js",
    "angular.json",
}
_RELAY_SNIPPETS = {
    "django": (
        "import os\n\n"
        "from strelton.relay import RelayConfig, django_view\n\n"
        "def relay_config():\n"
        "    return RelayConfig(dsn=os.environ[\"STRELTON_DSN\"], allowed_origins=(\"https://app.example\",))\n"
        "# urlpatterns += [path(\"strelton/relay\", django_view(relay_config()))]\n"
    ),
    "flask": (
        "import os\n\n"
        "from strelton.relay import RelayConfig, flask_blueprint\n\n"
        "def relay_config():\n"
        "    return RelayConfig(dsn=os.environ[\"STRELTON_DSN\"], allowed_origins=(\"https://app.example\",))\n"
        "# app.register_blueprint(flask_blueprint(relay_config()))\n"
    ),
    "fastapi": (
        "import os\n\n"
        "from strelton.relay import RelayConfig, fastapi_router\n\n"
        "def relay_config():\n"
        "    return RelayConfig(dsn=os.environ[\"STRELTON_DSN\"], allowed_origins=(\"https://app.example\",))\n"
        "# app.include_router(fastapi_router(relay_config()))\n"
    ),
}
_TARGET_SYMBOLS = {
    "django": ("application",),
    "flask": ("app",),
    "fastapi": ("app",),
    "celery": (),
    "lambda": ("lambda_handler",),
}
_CANDIDATES = {
    "django": ("wsgi.py", "asgi.py", "manage.py"),
    "flask": ("app.py", "wsgi.py", "application.py"),
    "fastapi": ("main.py", "app.py", "asgi.py"),
    "celery": ("celery.py", "tasks.py", "worker.py"),
    "lambda": ("lambda_function.py", "handler.py", "app.py"),
}


class WizardError(ValueError):
    pass


@dataclass(frozen=True)
class ProjectDetection:
    root: str
    frameworks: list[str]
    files: list[str]
    javascript: bool = False


@dataclass
class WizardChange:
    path: str
    before: str
    after: str

    def diff(self) -> str:
        return "".join(
            difflib.unified_diff(
                self.before.splitlines(keepends=True),
                self.after.splitlines(keepends=True),
                fromfile=self.path,
                tofile=self.path,
            )
        )


@dataclass
class WizardPlan:
    framework: str
    root: str
    changes: list[WizardChange] = field(default_factory=list)
    backup_id: str = field(default_factory=lambda: uuid.uuid4().hex)

    @property
    def backup_dir(self) -> Path:
        return Path(self.root) / ".strelton" / "backups" / self.backup_id

    def preview(self) -> str:
        return "".join(change.diff() for change in self.changes)

    def apply(self) -> list[str]:
        root = Path(self.root)
        for change in self.changes:
            path = root / change.path
            current = path.read_text(encoding="utf-8") if path.exists() else ""
            if current != change.before:
                raise WizardError(f"{change.path} changed since the plan was made")
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        manifest: list[dict[str, str]] = []
        for change in self.changes:
            path = root / change.path
            backup = self.backup_dir / change.path
            backup.parent.mkdir(parents=True, exist_ok=True)
            backup.write_text(change.before, encoding="utf-8")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(change.after, encoding="utf-8")
            manifest.append(
                {
                    "path": change.path,
                    "before": change.before,
                    "after": change.after,
                }
            )
        (self.backup_dir / "manifest.json").write_text(
            json.dumps(
                {
                    "framework": self.framework,
                    "created_at": time.time(),
                    "changes": manifest,
                },
                sort_keys=True,
            ),
            encoding="utf-8",
        )
        return [change.path for change in self.changes]

    def undo(self) -> list[str]:
        restored: list[str] = []
        root = Path(self.root)
        for change in self.changes:
            path = root / change.path
            if change.before:
                path.write_text(change.before, encoding="utf-8")
            elif path.exists():
                path.unlink()
            restored.append(change.path)
        return restored

    def verify(self) -> dict[str, Any]:
        root = Path(self.root)
        present = [
            change.path
            for change in self.changes
            if (root / change.path).exists()
            and _MARKER in (root / change.path).read_text(encoding="utf-8")
        ]
        return {
            "ok": len(present) == len(self.changes),
            "files": present,
            "framework": self.framework,
            "executed": False,
        }


def detect_project(root: str = ".") -> ProjectDetection:
    base = Path(root)
    files = [
        str(path.relative_to(base))
        for path in sorted(base.rglob("*"))
        if path.is_file()
        and ".git" not in path.parts
        and ".strelton" not in path.parts
        and path.name
        in {
            "requirements.txt",
            "pyproject.toml",
            "setup.py",
            "setup.cfg",
            "Pipfile",
            "manage.py",
            "wsgi.py",
            "asgi.py",
            "app.py",
            "main.py",
            "application.py",
            "celery.py",
            "tasks.py",
            "worker.py",
            "handler.py",
            "lambda_function.py",
            "package.json",
            "vite.config.js",
            "vite.config.ts",
            "next.config.js",
            "next.config.mjs",
            "nuxt.config.js",
            "nuxt.config.ts",
            "svelte.config.js",
            "angular.json",
        }
    ]
    text = "\n".join(
        (base / name).read_text(encoding="utf-8", errors="ignore").lower()
        for name in files
        if (base / name).is_file()
    )
    found: list[str] = []
    if "django" in text or "manage.py" in files:
        found.append("django")
    if "flask" in text:
        found.append("flask")
    if "fastapi" in text:
        found.append("fastapi")
    if "celery" in text:
        found.append("celery")
    if "lambda_handler" in text or "lambda_function" in text or "aws-lambda" in text:
        found.append("lambda")
    javascript = any(Path(name).name in _JS_MARKERS for name in files)
    return ProjectDetection(str(base), found, files, javascript)


def plan_wizard(
    framework: str,
    root: str = ".",
    *,
    relay: bool = False,
) -> WizardPlan:
    name = framework.lower()
    if name not in FRAMEWORKS:
        raise WizardError(f"unsupported framework: {framework}")
    base = Path(root)
    candidates = _CANDIDATES[name]
    target: Optional[str] = None
    for candidate in candidates:
        if (base / candidate).is_file():
            target = candidate
            break
    if target is None:
        target = "strelton_bootstrap.py"
    path = base / target
    before = path.read_text(encoding="utf-8") if path.exists() else ""
    symbols = _TARGET_SYMBOLS[name]
    if target != "strelton_bootstrap.py" and any(
        not re.search(rf"^\s*{re.escape(symbol)}\s*=", before, re.MULTILINE)
        and f"def {symbol}" not in before
        for symbol in symbols
    ):
        target = "strelton_bootstrap.py"
        path = base / target
        before = path.read_text(encoding="utf-8") if path.exists() else ""
    if _MARKER in before:
        raise WizardError(f"{target} already contains the wizard marker")
    snippet = _SNIPPETS[name] if target != "strelton_bootstrap.py" else _GENERIC_SNIPPET
    separator = "" if not before or before.endswith("\n") else "\n"
    after = before + separator + _MARKER + "\n" + snippet
    changes = [WizardChange(target, before, after)]
    detection = detect_project(root)
    if relay and detection.javascript and name in _RELAY_SNIPPETS:
        relay_path = base / "strelton_relay.py"
        relay_before = relay_path.read_text(encoding="utf-8") if relay_path.exists() else ""
        if _MARKER in relay_before:
            raise WizardError("strelton_relay.py already contains the wizard marker")
        relay_separator = "" if not relay_before or relay_before.endswith("\n") else "\n"
        changes.append(
            WizardChange(
                "strelton_relay.py",
                relay_before,
                relay_before + relay_separator + _MARKER + "\n" + _RELAY_SNIPPETS[name],
            )
        )
    return WizardPlan(
        framework=name,
        root=str(base),
        changes=changes,
    )


def apply_plan(plan: WizardPlan) -> list[str]:
    return plan.apply()


def undo_plan(plan: WizardPlan) -> list[str]:
    return plan.undo()


def verify_plan(plan: WizardPlan) -> dict[str, Any]:
    return plan.verify()


def undo_last(root: str = ".") -> list[str]:
    backups = Path(root) / ".strelton" / "backups"
    if not backups.is_dir():
        raise WizardError("no wizard backups found")
    directories = sorted(
        (path for path in backups.iterdir() if path.is_dir()),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    if not directories:
        raise WizardError("no wizard backups found")
    manifest_path = directories[0] / "manifest.json"
    if not manifest_path.is_file():
        raise WizardError("backup manifest is missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    restored: list[str] = []
    base = Path(root)
    for change in manifest.get("changes", []):
        path = base / str(change["path"])
        before = str(change.get("before", ""))
        if before:
            path.write_text(before, encoding="utf-8")
        elif path.exists():
            path.unlink()
        restored.append(str(change["path"]))
    return restored


__all__ = [
    "FRAMEWORKS",
    "ProjectDetection",
    "WizardChange",
    "WizardError",
    "WizardPlan",
    "apply_plan",
    "detect_project",
    "plan_wizard",
    "undo_last",
    "undo_plan",
    "verify_plan",
]
