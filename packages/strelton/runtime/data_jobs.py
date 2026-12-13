import functools
import inspect
import random
import time
from collections import Counter
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field
from typing import Any, Callable, Optional


@dataclass(frozen=True)
class DataOperation:
    library: str
    operation: str
    duration_ms: float
    rows: Optional[int]
    status: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "library": self.library,
            "operation": self.operation,
            "duration_ms": self.duration_ms,
            "rows": self.rows,
            "status": self.status,
        }


class DataOperationMonitor:
    def __init__(
        self,
        *,
        sample_rate: float = 1.0,
        max_operations: int = 500,
        seed: int = 0,
        handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    ) -> None:
        if not 0.0 <= sample_rate <= 1.0:
            raise ValueError("sample_rate must be between zero and one")
        if max_operations < 1:
            raise ValueError("max_operations must be positive")
        self.sample_rate = float(sample_rate)
        self.max_operations = int(max_operations)
        self.handler = handler
        self._rng = random.Random(seed)
        self._operations: list[DataOperation] = []
        self._dropped = 0

    def record(
        self,
        library: str,
        operation: str,
        *,
        duration_ms: float,
        rows: Optional[int] = None,
        status: str = "ok",
    ) -> Optional[DataOperation]:
        if not isinstance(library, str) or not library.strip():
            raise ValueError("library is required")
        if not isinstance(operation, str) or not operation.strip():
            raise ValueError("operation is required")
        if status not in {"ok", "error"}:
            raise ValueError("unsupported status")
        if not _finite(duration_ms) or duration_ms < 0:
            raise ValueError("duration_ms must be non-negative")
        if rows is not None and (type(rows) is not int or rows < 0):
            raise ValueError("rows must be a non-negative integer")
        if self.sample_rate <= 0.0 or (
            self.sample_rate < 1.0 and self._rng.random() > self.sample_rate
        ):
            self._dropped += 1
            return None
        entry = DataOperation(
            library=library.strip()[:64],
            operation=operation.strip()[:64],
            duration_ms=round(float(duration_ms), 3),
            rows=rows,
            status=status,
        )
        self._operations.append(entry)
        if len(self._operations) > self.max_operations:
            del self._operations[0]
        if self.handler is not None:
            self.handler({"type": "data_operation", **entry.as_dict()})
        return entry

    def summary(self) -> dict[str, Any]:
        libraries = Counter(entry.library for entry in self._operations)
        operations = Counter(entry.operation for entry in self._operations)
        durations = [entry.duration_ms for entry in self._operations]
        return {
            "operations": len(self._operations),
            "libraries": dict(libraries),
            "operations_by_name": dict(operations),
            "rows": sum(entry.rows or 0 for entry in self._operations),
            "errors": sum(1 for entry in self._operations if entry.status == "error"),
            "dropped": self._dropped,
            "average_duration_ms": round(sum(durations) / len(durations), 3)
            if durations
            else 0.0,
            "max_operations": self.max_operations,
            "sample_rate": self.sample_rate,
        }

    def event(self) -> dict[str, Any]:
        event = {"type": "data_operations", **self.summary()}
        if self.handler is not None:
            self.handler(event)
        return event

    def reset(self) -> None:
        self._operations.clear()
        self._dropped = 0


@dataclass
class JobSummary:
    runtime: str
    job_id: str
    tasks: int = 0
    stages: int = 0
    partitions: int = 0
    records: int = 0
    failures: int = 0
    status: str = "ok"
    started: float = field(default_factory=time.perf_counter, repr=False)

    def task(self, count: int = 1) -> None:
        self.tasks += _positive("count", count)

    def stage(self, count: int = 1) -> None:
        self.stages += _positive("count", count)

    def partition(self, count: int = 1) -> None:
        self.partitions += _positive("count", count)

    def add_records(self, count: int) -> None:
        self.records += _positive("count", count)

    def failure(self, count: int = 1) -> None:
        self.failures += _positive("count", count)
        self.status = "error"

    def as_dict(self) -> dict[str, Any]:
        return {
            "runtime": self.runtime,
            "job_id": self.job_id,
            "tasks": self.tasks,
            "stages": self.stages,
            "partitions": self.partitions,
            "records": self.records,
            "failures": self.failures,
            "status": self.status,
            "duration_ms": round((time.perf_counter() - self.started) * 1000.0, 3),
        }


@contextmanager
def track_job(
    runtime: str,
    job_id: str = "",
    *,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> Iterator[JobSummary]:
    if not isinstance(runtime, str) or not runtime.strip():
        raise ValueError("runtime is required")
    job = JobSummary(runtime.strip().lower()[:64], str(job_id or "")[:128])
    try:
        yield job
    except Exception:
        job.failure()
        raise
    finally:
        if handler is not None:
            handler({"type": "data_job", **job.as_dict()})


def spark_job(
    job_id: str = "",
    *,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> AbstractContextManager[JobSummary]:
    return track_job("spark", job_id, handler=handler)


def ray_job(
    job_id: str = "",
    *,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> AbstractContextManager[JobSummary]:
    return track_job("ray", job_id, handler=handler)


def dask_job(
    job_id: str = "",
    *,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> AbstractContextManager[JobSummary]:
    return track_job("dask", job_id, handler=handler)


def instrument_data_operation(
    func: Optional[Callable[..., Any]] = None,
    *,
    library: str,
    operation: Optional[str] = None,
    monitor: Optional[DataOperationMonitor] = None,
    row_counter: Optional[Callable[[Any], int]] = None,
) -> Callable[..., Any]:
    if func is None:
        return lambda target: instrument_data_operation(
            target,
            library=library,
            operation=operation,
            monitor=monitor,
            row_counter=row_counter,
        )
    name = operation or str(getattr(func, "__name__", "call"))
    if inspect.iscoroutinefunction(func):

        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            started = time.perf_counter()
            try:
                result = await func(*args, **kwargs)
            except Exception:
                if monitor is not None:
                    monitor.record(
                        library,
                        name,
                        duration_ms=(time.perf_counter() - started) * 1000.0,
                        rows=None,
                        status="error",
                    )
                raise
            if monitor is not None:
                monitor.record(
                    library,
                    name,
                    duration_ms=(time.perf_counter() - started) * 1000.0,
                    rows=_rows(result, row_counter),
                    status="ok",
                )
            return result

        return async_wrapper

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        started = time.perf_counter()
        status = "ok"
        try:
            result = func(*args, **kwargs)
        except Exception:
            status = "error"
            raise
        finally:
            if monitor is not None and status == "error":
                monitor.record(
                    library,
                    name,
                    duration_ms=(time.perf_counter() - started) * 1000.0,
                    rows=None,
                    status=status,
                )
        if monitor is not None:
            monitor.record(
                library,
                name,
                duration_ms=(time.perf_counter() - started) * 1000.0,
                rows=_rows(result, row_counter),
                status=status,
            )
        return result

    return wrapper


def _rows(result: Any, counter: Optional[Callable[[Any], int]]) -> Optional[int]:
    if counter is not None:
        try:
            value = counter(result)
        except Exception:
            return None
        return value if type(value) is int and value >= 0 else None
    if isinstance(result, (list, tuple, set, dict, str, bytes, bytearray)):
        return len(result)
    try:
        value = len(result)
    except Exception:
        return None
    return value if type(value) is int and value >= 0 else None


def _positive(label: str, value: int) -> int:
    if type(value) is not int or value < 1:
        raise ValueError(f"{label} must be a positive integer")
    return value


def _finite(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    try:
        return float(value) == float(value) and abs(float(value)) != float("inf")
    except (TypeError, ValueError, OverflowError):
        return False


__all__ = [
    "DataOperation",
    "DataOperationMonitor",
    "JobSummary",
    "dask_job",
    "instrument_data_operation",
    "ray_job",
    "spark_job",
    "track_job",
]
