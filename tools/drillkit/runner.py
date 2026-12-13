import contextlib
import io
import time
from collections.abc import Callable
from dataclasses import dataclass

from .evidence import DrillResult, EvidenceStore


@dataclass
class Drill:
    drill_id: str
    description: str
    run: Callable[[], DrillResult]


def run_drill(drill: Drill, store: EvidenceStore) -> DrillResult:
    start = time.perf_counter()
    stdout = io.StringIO()
    stderr = io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        try:
            result = drill.run()
        except Exception as exc:
            result = DrillResult(
                drill.drill_id,
                False,
                (time.perf_counter() - start) * 1000.0,
                {"no_exception": False},
                repr(exc),
            )
    store.write(result, stdout.getvalue(), stderr.getvalue())
    return result
