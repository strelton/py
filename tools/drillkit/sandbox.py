import os
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "packages" / "strelton" / "src"


@dataclass
class CommandResult:
    argv: list[str]
    returncode: int
    stdout: str
    stderr: str
    duration_ms: float


def base_env() -> dict[str, str]:
    env = dict(os.environ)
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(SRC) if not existing else f"{SRC}{os.pathsep}{existing}"
    return env


def run_command(
    argv: list[str],
    cwd: Path = ROOT,
    env: dict[str, str] | None = None,
    timeout: float = 120.0,
) -> CommandResult:
    start = time.perf_counter()
    try:
        completed = subprocess.run(
            argv,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )
        return CommandResult(
            argv,
            completed.returncode,
            completed.stdout,
            completed.stderr,
            (time.perf_counter() - start) * 1000.0,
        )
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout or ""
        stderr = exc.stderr or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode("utf-8", "replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", "replace")
        return CommandResult(
            argv,
            -9,
            stdout,
            f"{stderr}\ntimeout after {timeout}s",
            (time.perf_counter() - start) * 1000.0,
        )


def interpreter_argv(python: str, code: str) -> list[str]:
    return ["uv", "run", "--no-project", "--python", python, "python", "-c", code]
