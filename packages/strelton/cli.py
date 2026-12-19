import argparse
import json
import os
import re
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Optional

_KEY_RE = re.compile(r"^bra_(pub|live|test|pat|sa)_[A-Za-z0-9_-]+$")


class _CLIError(Exception):
    def __init__(self, message: str, next_step: str) -> None:
        super().__init__(message)
        self.message = message
        self.next_step = next_step


def _config_dir() -> Path:
    override = os.environ.get("STRELTON_CONFIG_DIR")
    if override:
        return Path(override)
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "strelton"


def _read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_private(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(data, sort_keys=True), encoding="utf-8")
    os.chmod(temporary, 0o600)
    temporary.replace(path)


def _environment() -> dict[str, str]:
    env = dict(os.environ)
    stored = _read_json(_config_dir() / "config.json")
    for key, source in (
        ("STRELTON_DSN", "dsn"),
        ("STRELTON_ENVIRONMENT", "environment"),
        ("STRELTON_RELEASE", "release"),
    ):
        value = stored.get(source)
        if isinstance(value, str) and value:
            env.setdefault(key, value)
    return env


def _dsn(args: argparse.Namespace) -> str:
    value = args.dsn or _environment().get("STRELTON_DSN", "")
    if not value:
        raise _CLIError(
            "no DSN configured",
            "run strelton init --dsn ... or set STRELTON_DSN",
        )
    return value


def _login(args: argparse.Namespace) -> dict[str, Any]:
    token = args.token or os.environ.get("STRELTON_API_TOKEN", "")
    if not token:
        raise _CLIError("token required", "pass --token or set STRELTON_API_TOKEN")
    match = _KEY_RE.match(token)
    if match is None:
        raise _CLIError(
            "invalid token",
            "expected bra_pub_, bra_live_, bra_test_, bra_pat_ or bra_sa_",
        )
    kind = match.group(1)
    _write_private(
        _config_dir() / "credentials.json",
        {"token": token, "kind": kind, "project": args.project},
    )
    from .core.connection import key_fingerprint

    return {
        "ok": True,
        "authenticated": True,
        "kind": kind,
        "project": args.project,
        "key_fingerprint": key_fingerprint(token),
    }


def _whoami(_args: argparse.Namespace) -> dict[str, Any]:
    credentials = _read_json(_config_dir() / "credentials.json")
    token = credentials.get("token")
    if not isinstance(token, str) or not token:
        raise _CLIError("not logged in", "run strelton login --token ...")
    from .core.connection import key_fingerprint

    return {
        "ok": True,
        "authenticated": True,
        "kind": credentials.get("kind", ""),
        "project": credentials.get("project", ""),
        "key_fingerprint": key_fingerprint(token),
    }


def _init(args: argparse.Namespace) -> dict[str, Any]:
    from .core.connection import parse_connection

    dsn = args.dsn or os.environ.get("STRELTON_DSN", "")
    if not dsn:
        raise _CLIError("no DSN", "pass --dsn or set STRELTON_DSN")
    connection = parse_connection(dsn)
    _write_private(
        _config_dir() / "config.json",
        {
            "dsn": dsn,
            "environment": args.environment or connection.environment,
            "release": args.release or connection.release,
        },
    )
    result: dict[str, Any] = {
        "ok": True,
        "initialized": True,
        "connection": connection.redacted(),
    }
    framework = getattr(args, "framework", None)
    if framework:
        from .ops.wizard import WizardError, plan_wizard

        try:
            plan = plan_wizard(
                framework,
                getattr(args, "root", "."),
                relay=bool(getattr(args, "relay", False)),
            )
        except WizardError as exc:
            raise _CLIError(str(exc), "inspect the project and retry") from exc
        result["framework"] = plan.framework
        result["backup_id"] = plan.backup_id
        result["files"] = [change.path for change in plan.changes]
        if getattr(args, "plan", False):
            result["preview"] = plan.preview()
        else:
            result["applied"] = plan.apply()
            result["verify"] = plan.verify()
    return result


def _doctor(args: argparse.Namespace) -> dict[str, Any]:
    from .ops.doctor import run_doctor

    report = run_doctor(env=_environment())
    checks = report.get("checks", {})
    error = checks.get("config_error")
    if error and not getattr(args, "verbose", False):
        detail = checks.get("config_error_detail")
        message = f"configuration error: {error}" + (f": {detail}" if detail else "")
        raise _CLIError(
            message,
            "fix STRELTON_DSN or run strelton init --dsn ... (use --verbose for the full report)",
        )
    return report


def _send_event(args: argparse.Namespace) -> dict[str, Any]:
    import strelton

    dsn = _dsn(args)
    initialized = strelton.init(dsn=dsn, dry_run=args.dry_run, mode=args.mode)
    if not initialized:
        raise _CLIError(
            "initialisation failed",
            "check the DSN and STRELTON_ENABLED",
        )
    event_id = strelton.capture_message(args.message, args.severity)
    strelton.flush(5.0)
    strelton.close()
    return {
        "ok": event_id is not None,
        "sent": event_id is not None,
        "event_id": event_id,
        "dry_run": args.dry_run,
    }


def _run(args: argparse.Namespace) -> dict[str, Any]:
    import runpy

    import strelton

    dsn = args.dsn or _environment().get("STRELTON_DSN", "")
    if not dsn:
        raise _CLIError("no DSN configured", "pass --dsn or set STRELTON_DSN")
    target = args.module or args.target
    if not target:
        raise _CLIError(
            "no script or module",
            "pass a script path, or -m module",
        )
    if args.module and args.target:
        raise _CLIError("choose a script or -m module", "not both")
    extra = list(args.args)
    module_name: Optional[str] = None
    script_path: Optional[str] = None
    if args.module:
        if not target or target.startswith("-"):
            raise _CLIError("module name required", "pass -m package.module")
        name = args.name or target
        module_name = target
        argv = [target, *extra]
    else:
        script = Path(target)
        if not script.is_file():
            raise _CLIError(
                "script not found",
                f"check the path {target}",
            )
        name = args.name or script.stem
        script_path = str(script)
        argv = [script_path, *extra]

    def command() -> Any:
        if module_name is not None:
            return runpy.run_module(module_name, run_name="__main__", alter_sys=True)
        if script_path is not None:
            return runpy.run_path(script_path, run_name="__main__")
        return None

    initialized = strelton.init(
        dsn=dsn,
        dry_run=args.dry_run,
        mode=args.mode,
        environment=args.environment,
    )
    if not initialized:
        raise _CLIError(
            "initialisation failed",
            "check the DSN and STRELTON_ENABLED",
        )
    saved_argv = sys.argv
    code = 0
    try:
        sys.argv = argv
        with strelton.monitor(name, args.schedule, args.environment):
            command()
    except SystemExit as exc:
        code = _exit_code(exc.code)
    except KeyboardInterrupt:
        code = 130
    except BaseException as exc:
        strelton.capture_exception(exc)
        code = 1
    finally:
        sys.argv = saved_argv
        strelton.flush(5.0)
        strelton.close()
    return {
        "ok": code == 0,
        "exit_code": code,
        "check_in": name,
        "dry_run": args.dry_run,
    }


def _exit_code(value: object) -> int:
    if value is None:
        return 0
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        print(value, file=sys.stderr)
        return 1
    return 1


def _config_show(_args: argparse.Namespace) -> dict[str, Any]:
    from .core.config import Config

    config = Config.from_environment(_environment())
    return {"ok": True, "config": config.redacted()}


def _dev(args: argparse.Namespace) -> dict[str, Any]:
    from .ops.dev_viewer import run_dev_server

    server = run_dev_server(port=args.port)
    print(f"Strelton dev viewer: {server.url}")
    print(f"DSN: {server.dsn}")
    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        return {"ok": True, "events": len(server.store.snapshot())}
    finally:
        server.close()


def _manifest(_args: argparse.Namespace) -> dict[str, Any]:
    from .core.manifest import data_manifest

    return {"ok": True, "manifest": data_manifest(env=_environment())}


def _explain(args: argparse.Namespace) -> dict[str, Any]:
    from .ops.explain import event_url, explain_event, explain_text, fetch_event

    if (
        args.event_id
        and not args.remote
        and not args.file
        and args.event_id.upper().startswith("STR-")
    ):
        from .ops.error_codes import explain_code

        try:
            code = explain_code(args.event_id)
        except KeyError as exc:
            raise _CLIError(str(exc), "run `strelton explain STR-1001`") from exc
        return {
            "ok": True,
            "explanation": code,
            "text": f"{code['code']}: {code['title']}\nFix: {code['fix']}\nDocs: {code['docs']}",
        }
    if args.remote:
        base = args.url or os.environ.get("STRELTON_API_URL", "")
        token = args.token or os.environ.get("STRELTON_API_TOKEN", "")
        if not args.event_id:
            raise _CLIError("remote explain needs an event id", "pass the event id")
        if not base:
            raise _CLIError(
                "remote explain needs a URL",
                "pass --url or set STRELTON_API_URL",
            )
        if not token:
            raise _CLIError(
                "remote explain needs a token",
                "pass --token or set STRELTON_API_TOKEN",
            )
        try:
            event = fetch_event(event_url(base, args.event_id), token)
        except Exception as exc:
            raise _CLIError("remote event lookup failed", str(exc)) from exc
    else:
        if args.file:
            raw = Path(args.file).read_text(encoding="utf-8")
        elif not sys.stdin.isatty():
            raw = sys.stdin.read()
        else:
            raise _CLIError(
                "explain needs an event payload",
                "pass --file or pipe JSON on stdin",
            )
        try:
            event = json.loads(raw)
        except ValueError as exc:
            raise _CLIError("invalid event JSON", str(exc)) from exc
        if not isinstance(event, dict):
            raise _CLIError("event payload must be an object", "check the JSON")
    explanation = explain_event(event)
    if args.event_id and not args.remote:
        explanation["event_id"] = args.event_id
    return {
        "ok": True,
        "explanation": explanation,
        "text": explain_text(explanation),
    }


def _wizard(args: argparse.Namespace) -> dict[str, Any]:
    from .ops.wizard import WizardError, detect_project, plan_wizard, undo_last

    try:
        if args.wizard_command == "detect":
            detection = detect_project(args.root)
            return {
                "ok": True,
                "detection": {
                    "root": detection.root,
                    "frameworks": detection.frameworks,
                    "files": detection.files,
                    "javascript": detection.javascript,
                },
            }
        if args.wizard_command == "undo":
            return {"ok": True, "restored": undo_last(args.root)}
        plan = plan_wizard(args.framework, args.root, relay=args.relay)
        if args.wizard_command == "plan":
            return {
                "ok": True,
                "framework": plan.framework,
                "backup_id": plan.backup_id,
                "files": [change.path for change in plan.changes],
                "preview": plan.preview(),
            }
        return {
            "ok": True,
            "framework": plan.framework,
            "backup_id": plan.backup_id,
            "applied": plan.apply(),
            "verify": plan.verify(),
        }
    except WizardError as exc:
        raise _CLIError(str(exc), "inspect the project and retry") from exc


def _deps_inventory(_args: argparse.Namespace) -> dict[str, Any]:
    from .ops.inventory import import_inventory

    return {"ok": True, "inventory": import_inventory()}


def _coldstart(args: argparse.Namespace) -> dict[str, Any]:
    from .ops.coldstart import analyze_importtime, capture_importtime

    if args.capture_module:
        try:
            report = capture_importtime(args.capture_module, limit=args.limit)
        except (OSError, ValueError) as exc:
            raise _CLIError("module import failed", "check the module name") from exc
        return {"ok": True, **report}
    try:
        text = Path(args.importtime).read_text(encoding="utf-8")
    except OSError as exc:
        raise _CLIError("importtime file could not be read", "check the path") from exc
    return {"ok": True, **analyze_importtime(text, limit=args.limit)}


def _deps_audit(_args: argparse.Namespace) -> dict[str, Any]:
    from .ops.dependency_audit import dependency_report

    return dependency_report()


def _sourcebundle(args: argparse.Namespace) -> dict[str, Any]:
    from .ops.source_context import create_source_bundle

    result = create_source_bundle(
        [Path(item) for item in args.path],
        Path(args.output),
    )
    payload: dict[str, Any] = {
        "ok": True,
        "path": str(result.path),
        "files": len(result.files),
        "bytes": result.bytes_written,
    }
    if getattr(args, "verify", False):
        from .ops.source_context import verify_source_bundle

        payload["verified"] = verify_source_bundle(result.path)
    if args.upload:
        token = os.environ.get("STRELTON_API_TOKEN", "")
        url = args.url or os.environ.get("STRELTON_API_URL", "")
        if not token:
            raise _CLIError(
                "source bundle upload requires a token",
                "set STRELTON_API_TOKEN",
            )
        if not url:
            raise _CLIError(
                "source bundle upload requires a URL",
                "pass --url or set STRELTON_API_URL",
            )
        payload["status"] = _upload_source_bundle(result.path, url, token)
    return payload


def _upload_source_bundle(path: Path, url: str, token: str) -> int:
    import urllib.error
    import urllib.request

    request = urllib.request.Request(
        url.rstrip("/") + "/source-bundles",
        data=path.read_bytes(),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/zip",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return int(response.status)
    except (urllib.error.URLError, OSError) as exc:
        raise _CLIError("source bundle upload failed", str(exc)) from exc


def _dispatch(args: argparse.Namespace) -> dict[str, Any]:
    if args.command == "login":
        return _login(args)
    if args.command == "whoami":
        return _whoami(args)
    if args.command == "init":
        return _init(args)
    if args.command == "doctor":
        return _doctor(args)
    if args.command == "verify":
        return _verify(args)
    if args.command == "privacy-test":
        return _privacy_test(args)
    if args.command == "send-event":
        return _send_event(args)
    if args.command == "run":
        return _run(args)
    if args.command == "config" and args.config_command == "show":
        return _config_show(args)
    if args.command == "config" and args.config_command == "lint":
        return _config_lint(args)
    if args.command == "sourcebundle":
        return _sourcebundle(args)
    if args.command == "template":
        return _template(args)
    if args.command == "sourcemaps" and args.sourcemaps_command == "upload":
        return _sourcemaps_upload(args)
    if args.command == "dev":
        return _dev(args)
    if args.command == "manifest":
        return _manifest(args)
    if args.command == "explain":
        return _explain(args)
    if args.command == "deps" and args.deps_command == "inventory":
        return _deps_inventory(args)
    if args.command == "deps" and args.deps_command == "audit":
        return _deps_audit(args)
    if args.command == "wizard":
        return _wizard(args)
    if args.command == "coldstart":
        return _coldstart(args)
    if args.command == "cloud" and args.cloud_command == "serve":
        return _cloud(args)
    raise _CLIError("unknown command", "run strelton --help")


def _privacy_test(args: argparse.Namespace) -> dict[str, Any]:
    from .ops.privacy import run_privacy_test

    return run_privacy_test(key=args.key)


def _sourcemaps_upload(args: argparse.Namespace) -> dict[str, Any]:
    from .ops.sourcemaps import upload_sourcemaps

    token = args.token or os.environ.get("STRELTON_API_TOKEN", "")
    try:
        return upload_sourcemaps(Path(args.path), args.url, token)
    except ValueError as exc:
        raise _CLIError(str(exc), "pass --token and --url") from exc


def _config_lint(args: argparse.Namespace) -> dict[str, Any]:
    from .ops.config_lint import lint_file

    return lint_file(args.file or None)


def _template(args: argparse.Namespace) -> dict[str, Any]:
    from .ops.templates import write_template

    try:
        return write_template(args.framework, Path(args.output))
    except ValueError as exc:
        raise _CLIError(str(exc), "choose plain, flask, fastapi or django") from exc


def _verify(args: argparse.Namespace) -> dict[str, Any]:
    from .ops.verify import run_verify

    dsn = args.dsn or _environment().get("STRELTON_DSN", "")
    return run_verify(dsn or None, framework=args.framework, timeout=args.timeout)


def _cloud(args: argparse.Namespace) -> dict[str, Any]:
    from .cloud import CloudControlPlane, CloudServer

    token = args.admin_token or os.environ.get("STRELTON_CLOUD_ADMIN_TOKEN", "")
    if not token:
        raise _CLIError(
            "cloud admin token required",
            "pass --admin-token or set STRELTON_CLOUD_ADMIN_TOKEN",
        )
    control = CloudControlPlane(
        storage_path=args.storage,
        metadata_path=args.metadata or None,
        admin_token=token,
        rate_limit_per_second=args.rate_limit,
    )
    try:
        server = CloudServer(control, host=args.host, port=args.port).start()
    except OSError as exc:
        control.close()
        raise _CLIError(
            f"cannot start cloud server: {exc}",
            "choose another --host or --port",
        ) from exc
    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        return {"ok": True, "url": server.url, "storage": args.storage}
    finally:
        server.close()


def _human(result: dict[str, Any]) -> str:
    stages = result.get("stages")
    if isinstance(stages, list):
        lines: list[str] = []
        for stage in stages:
            if not isinstance(stage, dict):
                continue
            marker = "[ok]" if stage.get("ok") else "[FAIL]"
            lines.append(f"{marker} {stage.get('stage')}: {stage.get('detail')}")
            if not stage.get("ok") and stage.get("fix"):
                lines.append(f"       fix: {stage['fix']}")
        lines.append("PASS" if result.get("ok") else "FAIL")
        return "\n".join(lines)
    files = result.get("files")
    if isinstance(files, list) and result.get("mode"):
        lines = [f"{result.get('mode')} {result.get('root')}"]
        for entry in files:
            if not isinstance(entry, dict):
                continue
            state = "applied" if entry.get("applied") else "preview"
            lines.append(f"[{state}] {entry.get('path')}")
            for match in entry.get("matches") or ():
                lines.append(f"  line {match.get('line')}: {match.get('text')}")
            for token in entry.get("unsupported") or ():
                lines.append(f"  unsupported: {token}")
        lines.append("PASS" if result.get("ok") else "FAIL")
        return "\n".join(lines)
    return "\n".join(f"{key}: {value}" for key, value in sorted(result.items()))


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="strelton")
    parser.add_argument("--json", action="store_true", help="print JSON")
    subparsers = parser.add_subparsers(dest="command", required=True)
    login = subparsers.add_parser("login")
    login.add_argument("--token")
    login.add_argument("--project", default="")
    subparsers.add_parser("whoami")
    init = subparsers.add_parser("init")
    init.add_argument("--dsn")
    init.add_argument("--environment")
    init.add_argument("--release")
    init.add_argument("--framework")
    init.add_argument("--root", default=".")
    init.add_argument("--relay", action="store_true")
    init.add_argument("--plan", action="store_true")
    doctor = subparsers.add_parser("doctor")
    doctor.add_argument("--verbose", action="store_true")
    privacy = subparsers.add_parser("privacy-test")
    privacy.add_argument("--key", default="")
    verify = subparsers.add_parser("verify")
    verify.add_argument("--dsn")
    verify.add_argument("--framework")
    verify.add_argument("--timeout", type=float, default=2.0)
    send = subparsers.add_parser("send-event")
    send.add_argument("--dsn")
    send.add_argument("--message", default="strelton cli test")
    send.add_argument("--severity", default="info")
    send.add_argument("--dry-run", action="store_true")
    send.add_argument(
        "--mode",
        default="inline",
        choices=("inline", "thread", "at_exit", "dry_run"),
    )
    run = subparsers.add_parser("run")
    run.add_argument("-m", "--module")
    run.add_argument("target", nargs="?")
    run.add_argument("args", nargs=argparse.REMAINDER)
    run.add_argument("--dsn")
    run.add_argument("--name")
    run.add_argument("--schedule")
    run.add_argument("--environment")
    run.add_argument("--dry-run", action="store_true")
    run.add_argument(
        "--mode",
        default="thread",
        choices=("inline", "thread", "at_exit", "dry_run"),
    )
    config_parser = subparsers.add_parser("config")
    config_sub = config_parser.add_subparsers(dest="config_command", required=True)
    config_sub.add_parser("show")
    config_lint = config_sub.add_parser("lint")
    config_lint.add_argument("--file", default="")
    template = subparsers.add_parser("template")
    template.add_argument("--framework", required=True)
    template.add_argument("--output", required=True)
    sourcemaps = subparsers.add_parser("sourcemaps")
    sourcemaps_sub = sourcemaps.add_subparsers(dest="sourcemaps_command", required=True)
    sourcemaps_upload = sourcemaps_sub.add_parser("upload")
    sourcemaps_upload.add_argument("--path", required=True)
    sourcemaps_upload.add_argument("--url", required=True)
    sourcemaps_upload.add_argument("--token", default="")
    dev = subparsers.add_parser("dev")
    dev.add_argument("--port", type=int, default=0)
    subparsers.add_parser("manifest")
    explain = subparsers.add_parser("explain")
    explain.add_argument("event_id", nargs="?")
    explain.add_argument("--file", default="")
    explain.add_argument("--remote", action="store_true")
    explain.add_argument("--url", default="")
    explain.add_argument("--token", default="")
    deps = subparsers.add_parser("deps")
    deps_sub = deps.add_subparsers(dest="deps_command", required=True)
    deps_sub.add_parser("inventory")
    deps_sub.add_parser("audit")
    coldstart = subparsers.add_parser("coldstart")
    source = coldstart.add_mutually_exclusive_group(required=True)
    source.add_argument("--importtime")
    source.add_argument("--capture-module")
    coldstart.add_argument("--limit", type=int, default=20)
    wizard = subparsers.add_parser("wizard")
    wizard_sub = wizard.add_subparsers(dest="wizard_command", required=True)
    detect = wizard_sub.add_parser("detect")
    detect.add_argument("--root", default=".")
    plan = wizard_sub.add_parser("plan")
    plan.add_argument("--framework", required=True)
    plan.add_argument("--root", default=".")
    plan.add_argument("--relay", action="store_true")
    apply = wizard_sub.add_parser("apply")
    apply.add_argument("--framework", required=True)
    apply.add_argument("--root", default=".")
    apply.add_argument("--relay", action="store_true")
    undo = wizard_sub.add_parser("undo")
    undo.add_argument("--root", default=".")
    sourcebundle = subparsers.add_parser("sourcebundle")
    sourcebundle.add_argument("--path", action="append", required=True)
    sourcebundle.add_argument("--output", default="strelton-sourcebundle.zip")
    sourcebundle.add_argument("--upload", action="store_true")
    sourcebundle.add_argument("--verify", action="store_true")
    sourcebundle.add_argument("--url", default="")
    cloud = subparsers.add_parser("cloud")
    cloud_sub = cloud.add_subparsers(dest="cloud_command", required=True)
    cloud_serve = cloud_sub.add_parser("serve")
    cloud_serve.add_argument("--host", default="127.0.0.1")
    cloud_serve.add_argument("--port", type=int, default=8080)
    cloud_serve.add_argument("--storage", default="strelton-cloud.db")
    cloud_serve.add_argument("--metadata", default="")
    cloud_serve.add_argument("--admin-token", default="")
    cloud_serve.add_argument(
        "--rate-limit",
        type=int,
        default=int(os.environ.get("STRELTON_CLOUD_RATE_LIMIT", "0")),
    )
    args = parser.parse_args(argv)
    try:
        result = _dispatch(args)
    except _CLIError as exc:
        payload = {"ok": False, "error": exc.message, "next": exc.next_step}
        if args.json:
            print(json.dumps(payload, sort_keys=True), file=sys.stderr)
        else:
            print(f"error: {exc.message}", file=sys.stderr)
            print(f"next: {exc.next_step}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, sort_keys=True))
    else:
        print(_human(result))
    return 0 if result.get("ok", True) else 1


__all__ = ["main"]


if __name__ == "__main__":
    raise SystemExit(main())
