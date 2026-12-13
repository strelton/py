import json

from strelton.pools import (
    PoolError,
    PoolObserver,
    attach_sqlalchemy,
    snapshot_from,
)


def main() -> int:
    checks: dict[str, bool] = {}
    observer = PoolObserver(limit=2)
    first = observer.observe("db", 10, 5, at=1.0)
    observer.observe("db", 10, 9, waiters=2, at=2.0)
    latest = observer.latest("db")
    summary = observer.summary("db")
    checks["observe"] = (
        first.utilization == 0.5
        and first.saturation == 0.5
        and latest is not None
        and latest.saturation == 1.1
    )
    checks["summary"] = (
        summary["samples"] == 2
        and summary["average_utilization"] == 0.7
        and summary["maximum_saturation"] == 1.1
        and summary["latest"]["waiters"] == 2
    )
    checks["limit"] = len(observer.snapshots("db")) == 2
    checks["findings"] = observer.findings(0.9) == [
        {"pool": "db", "saturation": 1.1, "waiters": 2}
    ]
    observer.observe("cache", 4, 1, at=3.0)
    checks["findings_filter"] = observer.findings(0.9) == [
        {"pool": "db", "saturation": 1.1, "waiters": 2}
    ]
    checks["clear"] = (
        observer.clear("db") is None
        and observer.latest("db") is None
        and observer.summary("db") == {"name": "db", "samples": 0}
    )
    observer.clear()
    checks["clear_all"] = observer.latest("cache") is None

    class FakePool:
        size = 20
        checkedout = 10
        overflow = 5
        waiters = 1

    snapshot = snapshot_from(FakePool(), "sql")
    checks["snapshot_from"] = (
        snapshot.size == 20
        and snapshot.checked_out == 10
        and snapshot.overflow == 5
        and snapshot.waiters == 1
        and snapshot.utilization == 0.5
    )
    try:
        from sqlalchemy import create_engine
        from sqlalchemy.pool import QueuePool
    except ImportError:
        checks["sqlalchemy"] = True
    else:
        engine = create_engine("sqlite://", poolclass=QueuePool)
        attached = PoolObserver()
        attach_sqlalchemy(engine, attached, name="sqlalchemy")
        with engine.connect():
            pass
        checks["sqlalchemy"] = len(attached.snapshots("sqlalchemy")) >= 2

    checks["invalid"] = all(
        (
            _raises(lambda: PoolObserver(limit=0)),
            _raises(lambda: observer.observe("db", 0, 0)),
            _raises(lambda: observer.observe("db", 10, -1)),
            _raises(lambda: observer.observe("db", 10, 1, waiters=True)),
            _raises(lambda: observer.findings(2.0)),
            _raises(lambda: snapshot_from(object())),
        )
    )
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _raises(function) -> bool:
    try:
        function()
    except PoolError:
        return True
    return False


if __name__ == "__main__":
    raise SystemExit(main())
