import functools
import inspect
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Optional

from strelton.runtime.jobs import Monitor


class SchedulerTimeoutError(TimeoutError):
    pass


@dataclass(frozen=True)
class SchedulerPolicy:
    catch_up: bool = True
    misfire_grace_time: float = 60.0
    timeout: float = 0.0


class SchedulerRunner:
    def __init__(self, policy: Optional[SchedulerPolicy] = None) -> None:
        self.policy = policy or SchedulerPolicy()
        self._lock = threading.Lock()
        self._last_run: dict[str, float] = {}

    def should_run(
        self,
        name: str,
        interval: float,
        *,
        now: Optional[float] = None,
    ) -> bool:
        current = time.monotonic() if now is None else float(now)
        with self._lock:
            last = self._last_run.get(name)
        if last is None:
            return True
        elapsed = current - last
        if elapsed < float(interval):
            return False
        if not self.policy.catch_up:
            return elapsed <= float(interval) + max(
                0.0, float(self.policy.misfire_grace_time)
            )
        return True

    def record(self, name: str, *, now: Optional[float] = None) -> None:
        with self._lock:
            self._last_run[name] = (
                time.monotonic() if now is None else float(now)
            )

    def run(
        self,
        name: str,
        function: Callable[..., Any],
        *args: Any,
        schedule: Optional[str] = None,
        **kwargs: Any,
    ) -> Any:
        started = time.monotonic()
        with Monitor(name, schedule):
            result = function(*args, **kwargs)
            elapsed = time.monotonic() - started
            if self.policy.timeout > 0 and elapsed > self.policy.timeout:
                self.record(name)
                raise SchedulerTimeoutError(
                    f"{name} exceeded {self.policy.timeout:.3f}s"
                )
        self.record(name)
        return result

    def wrap(
        self,
        name: str,
        function: Callable[..., Any],
        *,
        schedule: Optional[str] = None,
    ) -> Callable[..., Any]:
        if inspect.iscoroutinefunction(function):

            @functools.wraps(function)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                return await _run_async(self, name, function, schedule, *args, **kwargs)

            vars(async_wrapper)["_strelton_monitored"] = True
            return async_wrapper

        @functools.wraps(function)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            return self.run(name, function, *args, schedule=schedule, **kwargs)

        vars(wrapper)["_strelton_monitored"] = True
        return wrapper


async def _run_async(
    runner: SchedulerRunner,
    name: str,
    function: Callable[..., Any],
    schedule: Optional[str],
    *args: Any,
    **kwargs: Any,
) -> Any:
    started = time.monotonic()
    with Monitor(name, schedule):
        result = await function(*args, **kwargs)
        elapsed = time.monotonic() - started
        if runner.policy.timeout > 0 and elapsed > runner.policy.timeout:
            runner.record(name)
            raise SchedulerTimeoutError(
                f"{name} exceeded {runner.policy.timeout:.3f}s"
            )
    runner.record(name)
    return result


def instrument_apscheduler(
    scheduler: Any,
    *,
    policy: Optional[SchedulerPolicy] = None,
) -> Any:
    runner = SchedulerRunner(policy)
    original = getattr(scheduler, "add_job", None)
    if original is None:
        raise TypeError("scheduler has no add_job method")

    def add_job(
        func: Any = None,
        trigger: Any = None,
        args: Any = None,
        kwargs: Any = None,
        name: Optional[str] = None,
        **options: Any,
    ) -> Any:
        job_id = options.pop("id", None)
        if callable(func):
            label = name or job_id or getattr(func, "__name__", "scheduled-job")
            func = runner.wrap(str(label), func, schedule=str(trigger or ""))
        return original(
            func,
            trigger,
            args=args,
            kwargs=kwargs,
            id=job_id,
            name=name,
            **options,
        )

    scheduler.add_job = add_job
    return scheduler


def instrument_schedule(
    function: Callable[..., Any],
    *,
    name: str,
    schedule: str = "",
    policy: Optional[SchedulerPolicy] = None,
) -> Callable[..., Any]:
    return SchedulerRunner(policy).wrap(name, function, schedule=schedule)


def instrument_celery_beat(
    task: Callable[..., Any],
    *,
    name: str,
    schedule: str = "",
    policy: Optional[SchedulerPolicy] = None,
) -> Callable[..., Any]:
    return SchedulerRunner(policy).wrap(name, task, schedule=schedule)


def instrument_django_command(
    command: Callable[..., Any],
    *,
    name: str,
    policy: Optional[SchedulerPolicy] = None,
) -> Callable[..., Any]:
    return SchedulerRunner(policy).wrap(name, command)


__all__ = [
    "SchedulerPolicy",
    "SchedulerRunner",
    "SchedulerTimeoutError",
    "instrument_apscheduler",
    "instrument_celery_beat",
    "instrument_django_command",
    "instrument_schedule",
]
