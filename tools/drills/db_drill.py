import asyncio
import json
import sqlite3
from types import SimpleNamespace

from ingest.simulator import IngestServer

import strelton
from strelton.db import (
    db_span,
    django_execute_wrapper,
    emit_db_span,
    instrument_async_redis,
    instrument_asyncpg,
    instrument_pymongo,
    instrument_redis,
    instrument_sqlite3,
    sanitize_statement,
    statement_fingerprint,
)

KEY = "bra_test_" + "d" * 24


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

        sanitized = sanitize_statement(
            "SELECT * FROM users WHERE id = 42 AND name = 'alice'"
        )
        checks["sanitize"] = (
            sanitized == "SELECT * FROM users WHERE id = ? AND name = ?"
            and "alice" not in sanitized
            and "42" not in sanitized
        )
        checks["fingerprint"] = (
            statement_fingerprint("SELECT * FROM t WHERE id = 1")
            == statement_fingerprint("SELECT * FROM t WHERE id = 2")
            and len(statement_fingerprint("SELECT 1")) == 16
        )

        with db_span(
            "postgresql",
            statement="SELECT * FROM users WHERE name = 'secret'",
            target="app",
        ):
            pass
        strelton.flush(2.0)
        span = _last_span(server, "db")
        attributes = span.get("attributes", {})
        checks["db_span"] = (
            span.get("op") == "db"
            and attributes.get("db.system") == "postgresql"
            and attributes.get("db.system.name") == "postgresql"
            and attributes.get("db.namespace") == "app"
            and attributes.get("db.statement")
            == "SELECT * FROM users WHERE name = ?"
            and attributes.get("db.query.text")
            == "SELECT * FROM users WHERE name = ?"
            and bool(attributes.get("db.statement.fingerprint"))
            and "secret" not in json.dumps(span)
        )

        connection = sqlite3.connect(":memory:")
        wrapped = instrument_sqlite3(connection, target="memory")
        wrapped.execute("CREATE TABLE users (id INTEGER, name TEXT)")
        wrapped.execute("INSERT INTO users VALUES (?, ?)", (1, "alice"))
        cursor = wrapped.execute(
            "SELECT * FROM users WHERE name = ?",
            ("alice",),
        )
        rows = cursor.fetchall()
        connection.close()
        strelton.flush(2.0)
        sqlite_spans = [
            event
            for event in _spans(server)
            if event.get("attributes", {}).get("db.system") == "sqlite"
        ]
        checks["sqlite"] = (
            rows == [(1, "alice")]
            and len(sqlite_spans) >= 3
            and any(
                event.get("attributes", {}).get("db.statement")
                == "SELECT * FROM users WHERE name = ?"
                for event in sqlite_spans
            )
            and "alice" not in json.dumps(sqlite_spans)
        )

        class FakeAsync:
            async def fetch(self, statement: str, *args: object) -> list[int]:
                return [1]

        async def run_async() -> list[int]:
            proxy = instrument_asyncpg(FakeAsync(), target="pg")
            return await proxy.fetch("SELECT * FROM t WHERE id = $1", 7)

        checks["asyncpg"] = asyncio.run(run_async()) == [1]
        strelton.flush(2.0)
        checks["asyncpg_span"] = any(
            event.get("attributes", {}).get("db.system") == "postgresql"
            and event.get("attributes", {}).get("db.operation") == "fetch"
            for event in _spans(server)
        )

        checks["django"] = django_execute_wrapper(
            lambda sql, params, many, context: "ok",
            "SELECT * FROM t WHERE id = 9",
            [9],
            False,
            SimpleNamespace(connection=SimpleNamespace(alias="default")),
        ) == "ok"
        strelton.flush(2.0)
        checks["django_span"] = any(
            event.get("attributes", {}).get("db.system") == "django"
            and event.get("attributes", {}).get("db.statement")
            == "SELECT * FROM t WHERE id = ?"
            for event in _spans(server)
        )

        class FakeCollection:
            name = "users"

            def find(self, query: dict[str, object]) -> list[dict[str, object]]:
                return [query]

        found = instrument_pymongo(FakeCollection()).find(
            {"user_id": 7, "status": "active"}
        )
        checks["pymongo"] = found == [{"user_id": 7, "status": "active"}]
        strelton.flush(2.0)
        checks["pymongo_span"] = any(
            event.get("attributes", {}).get("db.system") == "mongodb"
            and event.get("attributes", {}).get("db.statement")
            == "find {user_id, status}"
            for event in _spans(server)
        )

        class FakeRedis:
            def execute_command(self, *args: object) -> str:
                return "OK"

        class FakeAsyncRedis:
            async def execute_command(self, *args: object) -> str:
                return "OK"

        checks["async_redis"] = (
            asyncio.run(
                instrument_async_redis(FakeAsyncRedis()).execute_command(
                    "GET", "secret-key"
                )
            )
            == "OK"
        )
        checks["redis"] = (
            instrument_redis(FakeRedis()).execute_command(
                "SET", "secret-key", "secret-value"
            )
            == "OK"
        )
        strelton.flush(2.0)
        checks["redis_span"] = any(
            event.get("attributes", {}).get("db.system") == "redis"
            and event.get("attributes", {}).get("db.statement") == "SET <args>"
            for event in _spans(server)
        )

        emit_db_span(
            "postgresql",
            "SELECT",
            "SELECT * FROM t WHERE id = 1",
            target="app",
            duration=0.02,
        )
        strelton.flush(2.0)
        emitted = _last_span(server, "db")
        checks["emit_duration"] = (
            emitted.get("duration_ms", 0) >= 0
            and emitted.get("attributes", {}).get("db.statement")
            == "SELECT * FROM t WHERE id = ?"
        )

        try:
            with db_span("sqlite", statement="SELECT 1"):
                raise ValueError("db error")
        except ValueError:
            pass
        strelton.flush(2.0)
        checks["error_status"] = _last_span(server, "db").get("status") == "error"
    finally:
        strelton.close()
        server.stop()
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _spans(server: IngestServer) -> list[dict[str, object]]:
    return [
        payload
        for request in server.requests()
        if isinstance(payload := request.get("payload"), dict)
        and payload.get("type") == "span"
    ]


def _last_span(server: IngestServer, op: str) -> dict[str, object]:
    for event in reversed(_spans(server)):
        if event.get("op") == op:
            return event
    return {}


if __name__ == "__main__":
    raise SystemExit(main())
