# ADR-0030 — Database Spans and Statement Sanitisation

Status: accepted
Date: 2026-12-13

## Context

Workbook P-048 and PCAP-T08, D02 to D04 and Q05 require database spans with sanitised statements for the major Python database clients, SQLAlchemy, Django ORM, pymongo and redis. SQL literals must be stripped, parameters must never be captured, and optional statement fingerprints must be available.

## Decision

- `strelton.db.db_span` opens a tracing span with `op="db"` and attributes `db.system`, `db.operation`, optional `db.target`, `db.statement` and `db.statement.fingerprint`. The span finishes with `ok` or `error`.
- `sanitize_statement` removes SQL comments, dollar-quoted strings, quoted strings, hex literals, named, positional and format parameters, and numeric literals. It collapses whitespace and bounds the statement at 2048 characters. Parameters are never accepted by the sanitiser.
- `statement_fingerprint` hashes the sanitised statement with SHA-256 and returns the first 16 hex characters. Values therefore share a fingerprint when only their literals differ.
- `instrument_connection` wraps a DB-API connection and cursor. `instrument_sqlite3`, `instrument_psycopg` and `instrument_pymysql` are named adapters. The wrapper records `execute` and `executemany` spans and never passes parameters to the span.
- `instrument_asyncpg` wraps async `execute`, `executemany`, `fetch`, `fetchrow` and `fetchval`.
- `instrument_sqlalchemy` attaches `before_cursor_execute` and `after_cursor_execute` listeners through the optional SQLAlchemy package and emits a span with the measured duration.
- `django_execute_wrapper` is compatible with Django's `connection.execute_wrapper` and uses the connection alias as the target.
- `instrument_pymongo` wraps common collection operations. A Mongo statement contains the operation and filter keys, never values.
- `instrument_redis` and `instrument_async_redis` wrap command execution. A Redis statement contains the command name and an `<args>` marker, never argument values.
- Database spans use the tracing pipeline and are delivered when tracing is enabled.

## Consequences and limits

- Sanitisation is a bounded regular-expression pass, not a SQL parser. Unusual dialects can leave a literal or remove an identifier-like token. Parameters are still never captured.
- SQLAlchemy is optional. Calling `instrument_sqlalchemy` without the package raises `ModuleNotFoundError`.
- Django integration is opt-in through the execute wrapper; the SDK does not monkeypatch Django.
- Mongo and Redis statements deliberately omit values. They are useful for operation and key-shape analysis, not for reproducing a command.
- Tracing must be enabled for database spans to reach the backend.
