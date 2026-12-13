import json

from strelton.accounting import AccountingError, RequestAccounting, accounting


def main() -> int:
    checks: dict[str, bool] = {}
    with accounting() as tracker:
        total = sum(range(10000))
        _ = total
    result = tracker.result
    checks["basic"] = (
        result is not None
        and result.cpu_ms >= 0
        and result.wall_ms >= 0
        and result.allocated_bytes == 0
        and result.peak_bytes == 0
    )

    with accounting(enable_tracemalloc=True) as traced:
        data = [bytearray(1024) for _ in range(32)]
        _ = len(data)
    traced_result = traced.result
    checks["allocation"] = (
        traced_result is not None
        and traced_result.allocated_bytes > 0
        and traced_result.peak_bytes > 0
    )
    checks["dict"] = (
        traced_result is not None
        and set(traced_result.as_dict())
        == {"cpu_ms", "wall_ms", "allocated_bytes", "peak_bytes"}
    )

    direct = RequestAccounting()
    direct.start()
    direct.stop()
    checks["direct"] = direct.result is not None
    checks["errors"] = all(
        (
            _raises(lambda: RequestAccounting().stop()),
            _raises(lambda: _double_start()),
        )
    )
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _double_start() -> None:
    tracker = RequestAccounting().start()
    try:
        tracker.start()
    finally:
        tracker.stop()


def _raises(function) -> bool:
    try:
        function()
    except AccountingError:
        return True
    return False


if __name__ == "__main__":
    raise SystemExit(main())
