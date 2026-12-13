import sys
import sysconfig
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Optional


@dataclass(frozen=True)
class ThreadingFacts:
    free_threaded: bool
    gil_enabled: Optional[bool]
    implementation: str
    version: str


@dataclass(frozen=True)
class ThreadStressResult:
    workers: int
    iterations: int
    completed: int
    errors: tuple[str, ...]
    elapsed: float


class ConcurrentCounter:
    def __init__(self, initial: int = 0) -> None:
        self._value = int(initial)
        self._lock = threading.Lock()

    def increment(self, amount: int = 1) -> int:
        with self._lock:
            self._value += int(amount)
            return self._value

    @property
    def value(self) -> int:
        with self._lock:
            return self._value


def gil_enabled() -> Optional[bool]:
    probe = getattr(sys, "_is_gil_enabled", None)
    if callable(probe):
        try:
            return bool(probe())
        except Exception:
            return None
    return not sysconfig.get_config_var("Py_GIL_DISABLED")


def is_free_threaded() -> bool:
    return gil_enabled() is False


def threading_facts() -> ThreadingFacts:
    enabled = gil_enabled()
    return ThreadingFacts(
        free_threaded=enabled is False,
        gil_enabled=enabled,
        implementation=sys.implementation.name,
        version=sys.version.split()[0],
    )


def run_thread_stress(
    action: Callable[[int, int], Any],
    *,
    workers: int = 8,
    iterations: int = 100,
    timeout: float = 10.0,
) -> ThreadStressResult:
    if workers < 1 or iterations < 1:
        raise ValueError("workers and iterations must be positive")
    barrier = threading.Barrier(workers)
    errors: list[str] = []
    completed = 0
    lock = threading.Lock()

    def worker(index: int) -> None:
        nonlocal completed
        try:
            barrier.wait(timeout=timeout)
        except threading.BrokenBarrierError as exc:
            with lock:
                errors.append(f"{index}: barrier: {exc}")
            return
        for iteration in range(iterations):
            try:
                action(index, iteration)
            except BaseException as exc:
                with lock:
                    errors.append(f"{index}:{iteration}: {type(exc).__name__}: {exc}")
            else:
                with lock:
                    completed += 1

    started = time.perf_counter()
    threads = [
        threading.Thread(target=worker, args=(index,), daemon=True)
        for index in range(workers)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout)
    alive = [thread.name for thread in threads if thread.is_alive()]
    if alive:
        raise TimeoutError(f"thread stress did not finish: {alive}")
    return ThreadStressResult(
        workers=workers,
        iterations=iterations,
        completed=completed,
        errors=tuple(errors),
        elapsed=time.perf_counter() - started,
    )


__all__ = [
    "ConcurrentCounter",
    "ThreadStressResult",
    "ThreadingFacts",
    "gil_enabled",
    "is_free_threaded",
    "run_thread_stress",
    "threading_facts",
]
