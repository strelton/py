import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
KEY = "bra_test_" + "a" * 24
DSN = f"http://{KEY}@127.0.0.1:9/demo"


def _run(script: str, cwd: Path) -> tuple[int, str, str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO / "packages")
    completed = subprocess.run(
        [sys.executable, "-c", script],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    return completed.returncode, completed.stdout, completed.stderr


def _payload(stdout: str) -> dict:
    for line in reversed(stdout.splitlines()):
        try:
            return json.loads(line)
        except ValueError:
            continue
    return {}


def _symlink_import() -> bool:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "real_mod.py").write_text(
            "def boom():\n    raise ValueError('symlinked module')\n",
            encoding="utf-8",
        )
        (root / "link_mod.py").symlink_to(root / "real_mod.py")
        (root / "main.py").write_text(
            f"""
import json, sys
sys.path.insert(0, {str(root)!r})
import strelton
from link_mod import boom
seen = []
strelton.init(dsn={DSN!r}, dry_run=True, mode="inline", handler=seen.append)
try:
    boom()
except ValueError as exc:
    strelton.capture_exception(exc)
frames = seen[0].get("frames", []) if seen else []
print(json.dumps({{"events": len(seen), "paths": [f.get("filename", "") for f in frames]}}))
""",
            encoding="utf-8",
        )
        env = dict(os.environ)
        env["PYTHONPATH"] = str(REPO / "packages")
        completed = subprocess.run(
            [sys.executable, str(root / "main.py")],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        code, stdout = completed.returncode, completed.stdout
        data = _payload(stdout)
        return (
            code == 0
            and data.get("events") == 1
            and any(str(path).endswith("link_mod.py") for path in data.get("paths", []))
        )


def _warnings_error() -> bool:
    with tempfile.TemporaryDirectory() as directory:
        script = f"""
import json, warnings
import strelton
warnings.simplefilter("error")
seen = []
strelton.init(dsn={DSN!r}, dry_run=True, mode="inline", handler=seen.append)
try:
    warnings.warn("deprecated path", DeprecationWarning)
except DeprecationWarning as exc:
    strelton.capture_exception(exc)
warnings.simplefilter("always")
for index in range(1000):
    warnings.warn(f"flood {{index}}", DeprecationWarning)
print(json.dumps({{"events": len(seen), "type": seen[0].get("type", "") if seen else ""}}))
"""
        code, stdout, _stderr = _run(script, Path(directory))
        data = _payload(stdout)
        return (
            code == 0
            and data.get("events") == 1
            and str(data.get("type", "")).endswith("DeprecationWarning")
        )


def _memory_error() -> bool:
    with tempfile.TemporaryDirectory() as directory:
        script = f"""
import json
import strelton
seen = []
strelton.init(dsn={DSN!r}, dry_run=True, mode="inline", handler=seen.append)
try:
    raise MemoryError("simulated allocation failure")
except MemoryError as exc:
    strelton.capture_exception(exc)
print(json.dumps({{"events": len(seen), "type": seen[0].get("type", "") if seen else ""}}))
"""
        code, stdout, _stderr = _run(script, Path(directory))
        data = _payload(stdout)
        return (
            code == 0
            and data.get("events") == 1
            and str(data.get("type", "")).endswith("MemoryError")
        )


def _spawn_forkserver() -> bool:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "worker.py").write_text(
            f"""
import json
from pathlib import Path
import strelton

def run(path):
    seen = []
    strelton.init(dsn={DSN!r}, dry_run=True, mode="inline", handler=seen.append)
    try:
        raise ValueError("child process")
    except ValueError as exc:
        strelton.capture_exception(exc)
    Path(path).write_text(json.dumps({{"events": len(seen)}}), encoding="utf-8")
""",
            encoding="utf-8",
        )
        (root / "driver.py").write_text(
            """
import json
import multiprocessing as mp
from pathlib import Path
from worker import run

if __name__ == "__main__":
    results = {}
    for method in ("spawn", "forkserver"):
        path = Path(f"result-{method}.json")
        context = mp.get_context(method)
        process = context.Process(target=run, args=(str(path),))
        process.start()
        process.join(30)
        results[method] = process.exitcode == 0 and path.exists() and json.loads(
            path.read_text(encoding="utf-8")
        ).get("events") == 1
    print(json.dumps(results))
""",
            encoding="utf-8",
        )
        env = dict(os.environ)
        env["PYTHONPATH"] = str(REPO / "packages")
        completed = subprocess.run(
            [sys.executable, str(root / "driver.py")],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        data = _payload(completed.stdout)
        return (
            completed.returncode == 0
            and data.get("spawn") is True
            and data.get("forkserver") is True
        )


def main() -> int:
    checks = {
        "symlink_import": _symlink_import(),
        "warnings_error": _warnings_error(),
        "memory_error": _memory_error(),
        "spawn_forkserver": _spawn_forkserver(),
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
