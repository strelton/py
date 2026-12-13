import json

from ingest.simulator import IngestServer

import strelton
from strelton.db import db_span
from strelton.n_plus_one import (
    NPlusOneDetector,
    detect_n_plus_one,
    enrich_slow_span,
)

KEY = "bra_test_" + "n" * 24


def main() -> int:
    server = IngestServer().start()
    dsn = f"http://{KEY}@127.0.0.1:{server.port}/demo"
    checks: dict[str, bool] = {}
    try:
        checks["init"] = strelton.init(
            dsn=dsn,
            mode="inline",
            tracing=True,
            traces_sample_rate=1.0,
        )
        for index in range(4):
            with db_span(
                "django",
                statement=f"SELECT * FROM users WHERE id = {index}",
            ):
                pass
        strelton.flush(2.0)
        spans = _db_spans(server)
        checks["sanitised"] = (
            len(spans) == 4
            and all(
                "id = 0" not in span.get("attributes", {}).get("db.statement", "")
                for span in spans
            )
        )
        findings = detect_n_plus_one(spans)
        checks["detected"] = (
            len(findings) == 1
            and findings[0].count == 4
            and "select_related" in findings[0].suggestion
            and bool(findings[0].fingerprint)
        )
        checks["threshold"] = detect_n_plus_one(spans, threshold=5) == []

        detector = NPlusOneDetector(threshold=3)
        first = None
        for _ in range(3):
            first = detector.observe(
                "SELECT * FROM orders WHERE user_id = 7",
                duration=0.01,
                system="sqlalchemy",
                frames=["view (app.py:10)"],
            )
        checks["detector"] = (
            first is not None
            and first.count == 3
            and first.frames == ("view (app.py:10)",)
            and "joinedload" in first.suggestion
        )
        detector.observe("SELECT * FROM orders WHERE user_id = 8", duration=0.02)
        checks["detector_snapshot"] = (
            len(detector.snapshot()) == 1
            and detector.snapshot()[0].count == 4
        )
        detector.reset()
        checks["detector_reset"] = detector.snapshot() == ()

        checks["slow"] = (
            enrich_slow_span({"duration": 1.2})["slow"] is True
            and enrich_slow_span({"duration": 0.1})["slow"] is False
            and enrich_slow_span({"duration": 1.2})["slow_threshold"] == 0.5
        )
    finally:
        strelton.close()
        server.stop()
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _db_spans(server: IngestServer) -> list[dict[str, object]]:
    return [
        payload
        for request in server.requests()
        if isinstance(payload := request.get("payload"), dict)
        and payload.get("type") == "span"
        and payload.get("op") == "db"
    ]


if __name__ == "__main__":
    raise SystemExit(main())
