from .evidence import DrillResult
from .sandbox import base_env, interpreter_argv, run_command

CORE_VERSION = "0.0.1"


def hello() -> DrillResult:
    code = "import strelton; print(strelton.__version__)"
    result = run_command(interpreter_argv("3.13", code), env=base_env())
    exit_ok = result.returncode == 0
    version_ok = result.stdout.strip() == CORE_VERSION
    return DrillResult(
        "hello",
        exit_ok and version_ok,
        result.duration_ms,
        {"exit_zero": exit_ok, "version_ok": version_ok},
        result.stderr.strip(),
        {"argv": " ".join(result.argv)},
    )
