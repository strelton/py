import atexit
import contextlib
import faulthandler
import io
import os
import re
import signal
import stat
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

_FRAME = re.compile(r'File "(?P<file>[^"]+)", line (?P<line>\d+) in (?P<function>.+)')
_THREAD = re.compile(r"^(Current thread|Thread) (?P<id>0x[0-9a-fA-F]+)")
_FATAL = re.compile(r"^Fatal Python error: (?P<reason>.+)$")
_FILE: Optional[Any] = None
_PATH: Optional[Path] = None
_WATCHDOG_FILE: Optional[Any] = None


@dataclass(frozen=True)
class ExitClassification:
    kind: str
    code: Optional[int]
    signal_number: Optional[int]
    oom_suspected: bool


def install_faulthandler(
    crash_dir: Optional[Path] = None,
    *,
    all_threads: bool = True,
) -> Path:
    global _FILE, _PATH
    if _FILE is not None and _PATH is not None:
        return _PATH
    directory = _ensure_dir(crash_dir)
    path = directory / f"faulthandler-{os.getpid()}-{time.time_ns()}.txt"
    file = io.FileIO(path, mode="ab")
    try:
        os.chmod(path, 0o600)
        faulthandler.enable(file=file, all_threads=all_threads)
    except Exception:
        file.close()
        path.unlink(missing_ok=True)
        raise
    _FILE = file
    _PATH = path
    atexit.register(_close)
    return path


def uninstall_faulthandler() -> None:
    global _FILE, _PATH
    faulthandler.disable()
    if _FILE is not None:
        with contextlib.suppress(OSError):
            _FILE.close()
    _FILE = None
    _PATH = None


def dump_watchdog(
    timeout: float = 5.0,
    crash_dir: Optional[Path] = None,
) -> Path:
    global _WATCHDOG_FILE
    directory = _ensure_dir(crash_dir)
    path = directory / f"watchdog-{os.getpid()}-{time.time_ns()}.txt"
    file = io.FileIO(path, mode="ab")
    os.chmod(path, 0o600)
    faulthandler.cancel_dump_traceback_later()
    _close_watchdog()
    _WATCHDOG_FILE = file
    faulthandler.dump_traceback_later(
        max(0.001, float(timeout)),
        repeat=False,
        file=file,
        exit=False,
    )
    return path


def cancel_watchdog() -> None:
    faulthandler.cancel_dump_traceback_later()
    _close_watchdog()


def read_crash_files(crash_dir: Optional[Path] = None) -> list[tuple[Path, str]]:
    directory = _ensure_dir(crash_dir)
    results: list[tuple[Path, str]] = []
    for path in sorted(directory.glob("*.txt")):
        try:
            if not path.is_file() or path.stat().st_size > 1024 * 1024:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if text.strip():
            results.append((path, text))
    return results


def deliver_crash_files(crash_dir: Optional[Path] = None) -> int:
    from strelton._facade import capture_event

    delivered = 0
    for path, text in read_crash_files(crash_dir):
        parsed = parse_faulthandler(text)
        event = {
            "type": "crash",
            "event_type": "crash",
            "source": "faulthandler",
            "severity": "fatal",
            "text": text[:65536],
            "fatal": parsed["fatal"],
            "threads": parsed["threads"],
            "truncated": parsed["truncated"],
            "crash_file": path.name,
        }
        event_id = capture_event(event)
        if event_id is None:
            continue
        delivered += 1
        with contextlib.suppress(OSError):
            path.unlink()
    return delivered


def parse_faulthandler(text: str) -> dict[str, Any]:
    fatal = ""
    threads: list[dict[str, Any]] = []
    current: Optional[dict[str, Any]] = None
    for line in text.splitlines():
        fatal_match = _FATAL.match(line.strip())
        if fatal_match:
            fatal = fatal_match.group("reason").strip()
            continue
        thread_match = _THREAD.match(line.strip())
        if thread_match:
            current = {
                "header": line.strip(),
                "current": thread_match.group(1) == "Current thread",
                "frames": [],
            }
            threads.append(current)
            continue
        frame_match = _FRAME.search(line)
        if frame_match and current is not None:
            current["frames"].append(
                {
                    "file": frame_match.group("file"),
                    "line": int(frame_match.group("line")),
                    "function": frame_match.group("function").strip(),
                }
            )
    return {
        "fatal": fatal,
        "threads": threads,
        "truncated": text.endswith("...\n") or "[truncated]" in text,
    }


def classify_exit(
    exit_code: Optional[int] = None,
    *,
    signal_number: Optional[int] = None,
    uncaught: Optional[BaseException] = None,
    oom_suspected: bool = False,
) -> ExitClassification:
    code = None
    if isinstance(exit_code, int):
        code = exit_code
    if signal_number is not None:
        return ExitClassification("signal", code, int(signal_number), False)
    if oom_suspected:
        return ExitClassification("oom_suspected", code, None, True)
    if uncaught is not None:
        return ExitClassification("uncaught_exception", code, None, False)
    if code is None or code == 0:
        return ExitClassification("normal", code, None, False)
    if code < 0:
        return ExitClassification("signal", code, -code, False)
    return ExitClassification("sys_exit", code, None, False)


def signal_name(number: int) -> str:
    try:
        return signal.Signals(number).name
    except ValueError:
        return f"signal-{number}"


def _ensure_dir(crash_dir: Optional[Path]) -> Path:
    if crash_dir is None:
        base = os.environ.get("STRELTON_CRASH_DIR")
        if not base:
            queue = os.environ.get("STRELTON_QUEUE_DIR", tempfile.gettempdir())
            base = str(Path(queue) / "strelton-crashes")
        directory = Path(base)
    else:
        directory = Path(crash_dir)
    directory.mkdir(parents=True, exist_ok=True)
    info = directory.stat()
    mode = stat.S_IMODE(info.st_mode)
    if mode & 0o002:
        raise PermissionError(f"crash directory is world-writable: {directory}")
    getuid = getattr(os, "getuid", None)
    if getuid is not None and info.st_uid != getuid():
        raise PermissionError(f"crash directory is owned by another user: {directory}")
    os.chmod(directory, 0o700)
    return directory


def _close_watchdog() -> None:
    global _WATCHDOG_FILE
    if _WATCHDOG_FILE is not None:
        with contextlib.suppress(OSError):
            _WATCHDOG_FILE.close()
    _WATCHDOG_FILE = None


def _close() -> None:
    global _FILE, _PATH
    _close_watchdog()
    if _FILE is not None:
        with contextlib.suppress(OSError):
            _FILE.close()
    _FILE = None
    _PATH = None


__all__ = [
    "ExitClassification",
    "cancel_watchdog",
    "classify_exit",
    "deliver_crash_files",
    "dump_watchdog",
    "install_faulthandler",
    "parse_faulthandler",
    "read_crash_files",
    "signal_name",
    "uninstall_faulthandler",
]
