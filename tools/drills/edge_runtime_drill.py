import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
KEY = "bra_test_" + "a" * 24
DSN = f"http://{KEY}@127.0.0.1:9/demo"


def _run(script: str, cwd: Path, python: str | None = None) -> tuple[int, str, str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO / "packages")
    completed = subprocess.run(
        [python or sys.executable, "-c", script],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    return completed.returncode, completed.stdout, completed.stderr


def _python_with(module: str) -> str | None:
    candidates = [
        sys.executable,
        str(Path(sys.base_prefix) / "bin" / "python3"),
        "/usr/local/bin/python3",
        shutil.which("python3") or "",
    ]
    for candidate in dict.fromkeys(candidates):
        if not candidate or not Path(candidate).exists():
            continue
        completed = subprocess.run(
            [candidate, "-c", f"import {module}"],
            capture_output=True,
            timeout=15,
        )
        if completed.returncode == 0:
            return candidate
    return None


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


def _editable_install() -> bool:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        source = root / "src"
        package = source / "edgepkg"
        package.mkdir(parents=True)
        (package / "__init__.py").write_text(
            "def boom():\n    raise ValueError('editable install')\n",
            encoding="utf-8",
        )
        relocated = root / "relocated"
        relocated.symlink_to(source, target_is_directory=True)
        venv = root / "venv"
        subprocess.run(
            [sys.executable, "-m", "venv", "--without-pip", str(venv)],
            check=True,
            capture_output=True,
            timeout=60,
        )
        site_packages = list((venv / "lib").glob("python*/site-packages"))
        if not site_packages:
            return False
        (site_packages[0] / "edgepkg.pth").write_text(
            str(relocated) + "\n", encoding="utf-8"
        )
        (root / "main.py").write_text(
            f"""
import json
import edgepkg
import strelton
from edgepkg import boom
seen = []
strelton.init(dsn={DSN!r}, dry_run=True, mode="inline", handler=seen.append)
try:
    boom()
except ValueError as exc:
    strelton.capture_exception(exc)
print(json.dumps({{"events": len(seen), "file": edgepkg.__file__}}))
""",
            encoding="utf-8",
        )
        env = dict(os.environ)
        env["PYTHONPATH"] = str(REPO / "packages")
        completed = subprocess.run(
            [str(venv / "bin" / "python"), str(root / "main.py")],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        data = _payload(completed.stdout)
        return (
            completed.returncode == 0
            and data.get("events") == 1
            and "relocated/edgepkg" in str(data.get("file", ""))
        )


def _fork_in_thread() -> bool:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        script = f"""
import json, os, threading, time
from pathlib import Path
import strelton

output = Path("result.json")
seen = []
strelton.init(dsn={DSN!r}, dry_run=True, mode="inline", handler=seen.append)

def child():
    try:
        raise ValueError("fork in thread")
    except ValueError as exc:
        strelton.capture_exception(exc)
    output.write_text(json.dumps({{"events": len(seen)}}), encoding="utf-8")
    os._exit(0)

def worker():
    pid = os.fork()
    if pid == 0:
        child()
    os.waitpid(pid, 0)

thread = threading.Thread(target=worker)
thread.start()
thread.join()
for _ in range(100):
    if output.exists():
        break
    time.sleep(0.05)
events = json.loads(output.read_text()).get("events") if output.exists() else 0
print(json.dumps({{"exists": output.exists(), "events": events}}))
"""
        code, stdout, _stderr = _run(script, root)
        data = _payload(stdout)
        return code == 0 and data.get("exists") is True and data.get("events") == 1


def _double_fork() -> bool:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        script = f"""
import json, os, time
from pathlib import Path
import strelton

output = Path("result.json")
seen = []
strelton.init(dsn={DSN!r}, dry_run=True, mode="inline", handler=seen.append)

pid = os.fork()
if pid == 0:
    os.setsid()
    grandchild = os.fork()
    if grandchild == 0:
        try:
            raise ValueError("double fork")
        except ValueError as exc:
            strelton.capture_exception(exc)
        output.write_text(json.dumps({{"events": len(seen)}}), encoding="utf-8")
        os._exit(0)
    os._exit(0)
os.waitpid(pid, 0)
for _ in range(100):
    if output.exists():
        break
    time.sleep(0.05)
events = json.loads(output.read_text()).get("events") if output.exists() else 0
print(json.dumps({{"exists": output.exists(), "events": events}}))
"""
        code, stdout, _stderr = _run(script, root)
        data = _payload(stdout)
        return code == 0 and data.get("exists") is True and data.get("events") == 1


def _gevent() -> bool | None:
    python = _python_with("gevent")
    if python is None:
        return None
    with tempfile.TemporaryDirectory() as directory:
        script = f"""
import json
import strelton
from gevent import monkey
monkey.patch_all()
import gevent

seen = []
strelton.init(dsn={DSN!r}, dry_run=True, mode="inline", handler=seen.append)

def work():
    try:
        raise ValueError("gevent")
    except ValueError as exc:
        strelton.capture_exception(exc)

greenlet = gevent.spawn(work)
greenlet.join(timeout=5)
print(json.dumps({{"events": len(seen), "ready": greenlet.ready()}}))
"""
        code, stdout, _stderr = _run(script, Path(directory), python)
        data = _payload(stdout)
        return code == 0 and data.get("events") == 1 and data.get("ready") is True


def _pypy() -> bool:
    pypy = shutil.which("pypy3")
    if pypy is None:
        return False
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "main.py").write_text(
            f"""
import json
import strelton
seen = []
strelton.init(dsn={DSN!r}, dry_run=True, mode="inline", handler=seen.append)
try:
    raise ValueError("pypy")
except ValueError as exc:
    strelton.capture_exception(exc)
print(json.dumps({{"events": len(seen), "type": seen[0].get("type", "") if seen else ""}}))
""",
            encoding="utf-8",
        )
        env = dict(os.environ)
        env["PYTHONPATH"] = str(REPO / "packages")
        completed = subprocess.run(
            [pypy, str(root / "main.py")],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        data = _payload(completed.stdout)
        return (
            completed.returncode == 0
            and data.get("events") == 1
            and str(data.get("type", "")).endswith("ValueError")
        )


def _subinterpreters() -> bool:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        output = root / "result.json"
        (root / "sub.py").write_text(
            f"""
import json
import strelton
seen = []
strelton.init(dsn={DSN!r}, dry_run=True, mode="inline", handler=seen.append)
try:
    raise ValueError("subinterpreter")
except ValueError as exc:
    strelton.capture_exception(exc)
open({str(output)!r}, "w", encoding="utf-8").write(json.dumps({{"events": len(seen)}}))
""",
            encoding="utf-8",
        )
        script = f"""
import _interpreters as interpreters
import json
from pathlib import Path

output = Path({str(output)!r})
code = Path("sub.py").read_text(encoding="utf-8")
interpreter = interpreters.create()
try:
    interpreters.run_string(interpreter, code)
finally:
    interpreters.destroy(interpreter)
events = json.loads(output.read_text()).get("events") if output.exists() else 0
print(json.dumps({{"exists": output.exists(), "events": events}}))
"""
        code, stdout, _stderr = _run(script, root)
        data = _payload(stdout)
        return code == 0 and data.get("exists") is True and data.get("events") == 1


def _pytest_host() -> bool | None:
    python = _python_with("pytest")
    if python is None:
        return None
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "test_edge.py").write_text(
            f"""
import strelton

def test_capture():
    seen = []
    assert strelton.init(dsn={DSN!r}, dry_run=True, mode="inline", handler=seen.append)
    try:
        raise ValueError("pytest host")
    except ValueError as exc:
        assert strelton.capture_exception(exc)
    assert seen and seen[0]["type"].endswith("ValueError")
""",
            encoding="utf-8",
        )
        env = dict(os.environ)
        env["PYTHONPATH"] = str(REPO / "packages")
        completed = subprocess.run(
            [python, "-m", "pytest", "-q", "test_edge.py"],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        return completed.returncode == 0

def _docker_layer() -> bool | None:
    docker = shutil.which("docker")
    if docker is None:
        return None
    base = [docker]
    if subprocess.run([docker, "info"], capture_output=True, timeout=15).returncode != 0:
        sudo = shutil.which("sudo")
        if sudo is None:
            return None
        if (
            subprocess.run(
                [sudo, "-n", docker, "info"], capture_output=True, timeout=15
            ).returncode
            != 0
        ):
            return None
        base = [sudo, "-n", docker]
    if (
        subprocess.run(
            [*base, "image", "inspect", "python:3.13-slim"],
            capture_output=True,
            timeout=15,
        ).returncode
        != 0
    ):
        return None
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "main.py").write_text(
            f"""
import json
import sys
sys.path.insert(0, "/opt/packages")
import strelton
seen = []
strelton.init(dsn={DSN!r}, dry_run=True, mode="inline", handler=seen.append)
try:
    raise ValueError("docker layer")
except ValueError as exc:
    strelton.capture_exception(exc)
print(json.dumps({{"events": len(seen), "cwd": sys.path[0]}}))
""",
            encoding="utf-8",
        )
        completed = subprocess.run(
            [
                *base,
                "run",
                "--rm",
                "--pull=never",
                "-v",
                f"{REPO / 'packages'}:/opt/packages:ro",
                "-v",
                f"{root}:/app:ro",
                "-w",
                "/app",
                "python:3.13-slim",
                "python",
                "main.py",
            ],
            capture_output=True,
            text=True,
            timeout=90,
        )
        data = _payload(completed.stdout)
        return completed.returncode == 0 and data.get("events") == 1

def main() -> int:
    checks = {
        "symlink_import": _symlink_import(),
        "editable_install": _editable_install(),
        "warnings_error": _warnings_error(),
        "memory_error": _memory_error(),
        "fork_in_thread": _fork_in_thread(),
        "double_fork": _double_fork(),
        "spawn_forkserver": _spawn_forkserver(),
        "gevent": _gevent(),
        "pypy": _pypy(),
        "subinterpreters": _subinterpreters(),
        "pytest_host": _pytest_host(),
    }
    docker = _docker_layer()
    checks["docker_layer"] = docker if docker is not None else "skipped"
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(value is not False for value in checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
