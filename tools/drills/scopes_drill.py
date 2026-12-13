import asyncio
import json
import threading

from strelton.scopes import (
    clear_global,
    configure_global,
    global_values,
    isolation,
    merged,
    run_in_context,
    scope,
    snapshot,
)


def main() -> int:
    clear_global()
    configure_global({"a": 1, "b": 2})
    base = merged()
    with scope(a=3, c=4):
        current = merged()
        with scope(a=5):
            nested = merged()
    after = merged()
    with isolation(a=10, d=11):
        isolated = merged()
        with scope(a=12):
            isolated_current = merged()
    configure_global({"b": None})
    removed = merged()
    with scope(task=7):
        async def read_async() -> dict:
            return merged()

        async_value = asyncio.run(read_async())
        captured = snapshot()
    thread_result = []

    def worker() -> None:
        thread_result.append(merged())
        thread_result.append(run_in_context(captured, merged))

    thread = threading.Thread(target=worker)
    thread.start()
    thread.join()
    checks = {
        "global": base == {"a": 1, "b": 2},
        "current": current == {"a": 3, "b": 2, "c": 4},
        "nested": nested == {"a": 5, "b": 2, "c": 4},
        "restored": after == {"a": 1, "b": 2},
        "isolation": isolated == {"a": 10, "b": 2, "d": 11},
        "isolation_current": isolated_current == {"a": 12, "b": 2, "d": 11},
        "removed": removed == {"a": 1},
        "async": async_value == {"a": 1, "task": 7},
        "thread_isolated": thread_result[0] == {"a": 1},
        "thread_propagated": thread_result[1] == {"a": 1, "task": 7},
        "global_copy": global_values() == {"a": 1},
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
