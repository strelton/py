from __future__ import annotations

import functools
import hashlib
import importlib
import re
import time
from collections.abc import Callable, Mapping
from typing import Any, Optional

from strelton.observability.tracing import start_span

_MAX_STATEMENT = 2048
_COMMENTS = re.compile(r"--[^\n]*|/\*.*?\*/", re.DOTALL)
_DOLLAR = re.compile(r"\$[A-Za-z0-9_]*\$.*?\$[A-Za-z0-9_]*\$", re.DOTALL)
_STRING = re.compile(r"'(?:[^'\\]|\\.|'')*'", re.DOTALL)
_HEX = re.compile(r"\b(?:0x[0-9a-fA-F]+|X'[0-9a-fA-F]*')\b")
_NUMBER = re.compile(r"(?<![\w.])[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?(?![\w.])")
_NAMED = re.compile(r"(?<![:]):[A-Za-z_][A-Za-z0-9_]*")
_ORACLE = re.compile(r":\d+")
_AT_NAMED = re.compile(r"(?<!@)@[A-Za-z_][A-Za-z0-9_]*")
_PYFORMAT = re.compile(r"%\([A-Za-z_][A-Za-z0-9_]*\)s|%s")
_POSITIONAL = re.compile(r"\$\d+")
_WHITESPACE = re.compile(r"\s+")
_OPERATION = re.compile(r"^\s*([A-Za-z]+)")


class DBSpan:
    def __init__(
        self,
        system: str,
        operation: Optional[str] = None,
        statement: Optional[str] = None,
        target: Optional[str] = None,
        attributes: Optional[Mapping[str, Any]] = None,
    ) -> None:
        self.system = str(system)
        self.statement = (
            sanitize_statement(statement) if statement is not None else None
        )
        self.operation = operation or _operation(statement) or "unknown"
        self.target = target
        self.attributes = dict(attributes or {})
        self.span: Optional[Any] = None

    def __enter__(self) -> DBSpan:
        name = f"{self.operation} {self.target}".strip()
        values: dict[str, Any] = {
            "db.system": self.system,
            "db.system.name": self.system,
            "db.operation": self.operation,
            "db.operation.name": self.operation,
        }
        if self.target:
            values["db.target"] = str(self.target)
            values["db.namespace"] = str(self.target)
        if self.statement:
            values["db.statement"] = self.statement
            values["db.query.text"] = self.statement
            values["db.statement.fingerprint"] = statement_fingerprint(
                self.statement
            )
        values.update(self.attributes)
        self.span = start_span(name or "db", op="db", attributes=values)
        self.span.__enter__()
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        if self.span is not None:
            if exc is not None:
                self.span.set_status("error", type(exc).__name__)
            else:
                self.span.set_status("ok")
            self.span.finish()


def db_span(
    system: str,
    operation: Optional[str] = None,
    statement: Optional[str] = None,
    target: Optional[str] = None,
    attributes: Optional[Mapping[str, Any]] = None,
) -> DBSpan:
    return DBSpan(
        system,
        operation=operation,
        statement=statement,
        target=target,
        attributes=attributes,
    )


def sanitize_statement(
    statement: str,
    *,
    max_length: int = _MAX_STATEMENT,
) -> str:
    text = str(statement)
    text = _DOLLAR.sub("?", text)
    text = _STRING.sub("?", text)
    text = _HEX.sub("?", text)
    text = _COMMENTS.sub(" ", text)
    text = _NAMED.sub("?", text)
    text = _ORACLE.sub("?", text)
    text = _AT_NAMED.sub("?", text)
    text = _PYFORMAT.sub("?", text)
    text = _POSITIONAL.sub("?", text)
    text = _NUMBER.sub("?", text)
    text = _WHITESPACE.sub(" ", text).strip()
    if len(text) > max_length:
        text = text[:max_length] + "...[truncated]"
    return text


def statement_fingerprint(statement: str) -> str:
    sanitized = sanitize_statement(statement)
    return hashlib.sha256(sanitized.encode("utf-8")).hexdigest()[:16]


def emit_db_span(
    system: str,
    operation: Optional[str],
    statement: Optional[str],
    *,
    target: Optional[str] = None,
    duration: float = 0.0,
    attributes: Optional[Mapping[str, Any]] = None,
) -> None:
    with db_span(
        system,
        operation=operation,
        statement=statement,
        target=target,
        attributes=attributes,
    ) as span:
        if span.span is not None and duration > 0:
            span.span.start_time = time.time() - duration


class CursorProxy:
    def __init__(
        self,
        cursor: Any,
        system: str,
        target: Optional[str] = None,
    ) -> None:
        self._cursor = cursor
        self._system = system
        self._target = target

    def execute(self, statement: str, parameters: Any = None) -> Any:
        with db_span(
            self._system,
            statement=statement,
            target=self._target,
        ) as span:
            if parameters is None:
                result = self._cursor.execute(statement)
            else:
                result = self._cursor.execute(statement, parameters)
            if span.span is not None:
                span.span.set_attribute(
                    "db.rows_affected",
                    _rowcount(self._cursor),
                )
            return result

    def executemany(self, statement: str, parameters: Any) -> Any:
        with db_span(
            self._system,
            operation="executemany",
            statement=statement,
            target=self._target,
        ) as span:
            result = self._cursor.executemany(statement, parameters)
            if span.span is not None:
                span.span.set_attribute(
                    "db.rows_affected",
                    _rowcount(self._cursor),
                )
            return result

    def __setattr__(self, name: str, value: Any) -> None:
        if name.startswith("_"):
            object.__setattr__(self, name, value)
        else:
            setattr(self._cursor, name, value)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._cursor, name)

    def __iter__(self) -> Any:
        return iter(self._cursor)

    def __next__(self) -> Any:
        return next(self._cursor)

    def __enter__(self) -> CursorProxy:
        self._cursor.__enter__()
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> Any:
        return self._cursor.__exit__(exc_type, exc, traceback)


class ConnectionProxy:
    def __init__(
        self,
        connection: Any,
        system: str,
        target: Optional[str] = None,
    ) -> None:
        self._connection = connection
        self._system = system
        self._target = target

    def cursor(self, *args: Any, **kwargs: Any) -> CursorProxy:
        return CursorProxy(
            self._connection.cursor(*args, **kwargs),
            self._system,
            self._target,
        )

    def execute(self, statement: str, parameters: Any = None) -> Any:
        return self.cursor().execute(statement, parameters)

    def executemany(self, statement: str, parameters: Any) -> Any:
        return self.cursor().executemany(statement, parameters)

    def commit(self) -> Any:
        with db_span(self._system, operation="commit", target=self._target):
            return self._connection.commit()

    def rollback(self) -> Any:
        with db_span(self._system, operation="rollback", target=self._target):
            return self._connection.rollback()

    def __setattr__(self, name: str, value: Any) -> None:
        if name.startswith("_"):
            object.__setattr__(self, name, value)
        else:
            setattr(self._connection, name, value)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._connection, name)

    def __enter__(self) -> ConnectionProxy:
        self._connection.__enter__()
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> Any:
        return self._connection.__exit__(exc_type, exc, traceback)


def instrument_connection(
    connection: Any,
    system: str,
    target: Optional[str] = None,
) -> ConnectionProxy:
    return ConnectionProxy(connection, system, target)


def instrument_sqlite3(
    connection: Any = None,
    target: Optional[str] = None,
) -> Any:
    if connection is None:
        instrument_sqlite3_module()
        return []
    return instrument_connection(connection, "sqlite", target)


def instrument_psycopg(
    connection: Any,
    target: Optional[str] = None,
) -> ConnectionProxy:
    return instrument_connection(connection, "postgresql", target)


def instrument_pymysql(
    connection: Any,
    target: Optional[str] = None,
) -> ConnectionProxy:
    return instrument_connection(connection, "mysql", target)


class AsyncConnectionProxy:
    def __init__(
        self,
        connection: Any,
        system: str,
        target: Optional[str] = None,
    ) -> None:
        self._connection = connection
        self._system = system
        self._target = target

    async def execute(self, statement: str, *args: Any, **kwargs: Any) -> Any:
        with db_span(self._system, statement=statement, target=self._target):
            return await self._connection.execute(statement, *args, **kwargs)

    async def executemany(self, statement: str, args: Any) -> Any:
        with db_span(
            self._system,
            operation="executemany",
            statement=statement,
            target=self._target,
        ):
            return await self._connection.executemany(statement, args)

    async def fetch(self, statement: str, *args: Any, **kwargs: Any) -> Any:
        with db_span(
            self._system,
            operation="fetch",
            statement=statement,
            target=self._target,
        ):
            return await self._connection.fetch(statement, *args, **kwargs)

    async def fetchrow(self, statement: str, *args: Any, **kwargs: Any) -> Any:
        with db_span(
            self._system,
            operation="fetchrow",
            statement=statement,
            target=self._target,
        ):
            return await self._connection.fetchrow(statement, *args, **kwargs)

    async def fetchval(self, statement: str, *args: Any, **kwargs: Any) -> Any:
        with db_span(
            self._system,
            operation="fetchval",
            statement=statement,
            target=self._target,
        ):
            return await self._connection.fetchval(statement, *args, **kwargs)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._connection, name)

    async def __aenter__(self) -> AsyncConnectionProxy:
        await self._connection.__aenter__()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> Any:
        return await self._connection.__aexit__(exc_type, exc, traceback)


def instrument_asyncpg(
    connection: Any,
    target: Optional[str] = None,
) -> AsyncConnectionProxy:
    return AsyncConnectionProxy(connection, "postgresql", target)


def instrument_sqlalchemy(engine: Any, target: Optional[str] = None) -> None:
    event = importlib.import_module("sqlalchemy").event

    started: dict[int, tuple[float, str]] = {}

    def before(
        conn: Any,
        cursor: Any,
        statement: str,
        parameters: Any,
        context: Any,
        executemany: bool,
    ) -> None:
        started[id(context)] = (time.perf_counter(), statement)

    def after(
        conn: Any,
        cursor: Any,
        statement: str,
        parameters: Any,
        context: Any,
        executemany: bool,
    ) -> None:
        entry = started.pop(id(context), None)
        duration = time.perf_counter() - (entry[0] if entry else time.perf_counter())
        emit_db_span(
            "sqlalchemy",
            "executemany" if executemany else _operation(statement),
            statement,
            target=target,
            duration=duration,
        )

    event.listen(engine, "before_cursor_execute", before)
    event.listen(engine, "after_cursor_execute", after)


def django_execute_wrapper(
    execute: Callable[..., Any],
    sql: str,
    params: Any,
    many: bool,
    context: Any,
) -> Any:
    with db_span(
        "django",
        operation="executemany" if many else _operation(sql),
        statement=sql,
        target=_django_alias(context),
    ):
        return execute(sql, params, many, context)


def instrument_pymongo(collection: Any, target: Optional[str] = None) -> Any:
    return _MongoProxy(
        collection,
        target or getattr(collection, "name", None),
    )


class _MongoProxy:
    def __init__(self, collection: Any, target: Optional[str]) -> None:
        self._collection = collection
        self._target = target

    def _call(self, name: str, *args: Any, **kwargs: Any) -> Any:
        statement = _mongo_statement(name, args, kwargs)
        with db_span("mongodb", operation=name, statement=statement, target=self._target):
            return getattr(self._collection, name)(*args, **kwargs)

    def find(self, *args: Any, **kwargs: Any) -> Any:
        return self._call("find", *args, **kwargs)

    def find_one(self, *args: Any, **kwargs: Any) -> Any:
        return self._call("find_one", *args, **kwargs)

    def insert_one(self, *args: Any, **kwargs: Any) -> Any:
        return self._call("insert_one", *args, **kwargs)

    def insert_many(self, *args: Any, **kwargs: Any) -> Any:
        return self._call("insert_many", *args, **kwargs)

    def update_one(self, *args: Any, **kwargs: Any) -> Any:
        return self._call("update_one", *args, **kwargs)

    def update_many(self, *args: Any, **kwargs: Any) -> Any:
        return self._call("update_many", *args, **kwargs)

    def delete_one(self, *args: Any, **kwargs: Any) -> Any:
        return self._call("delete_one", *args, **kwargs)

    def delete_many(self, *args: Any, **kwargs: Any) -> Any:
        return self._call("delete_many", *args, **kwargs)

    def count_documents(self, *args: Any, **kwargs: Any) -> Any:
        return self._call("count_documents", *args, **kwargs)

    def aggregate(self, *args: Any, **kwargs: Any) -> Any:
        return self._call("aggregate", *args, **kwargs)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._collection, name)


def instrument_redis(client: Any, target: Optional[str] = None) -> Any:
    return _RedisProxy(client, target)


class _RedisProxy:
    def __init__(self, client: Any, target: Optional[str]) -> None:
        self._client = client
        self._target = target

    def execute_command(self, *args: Any, **kwargs: Any) -> Any:
        command = str(args[0]) if args else "command"
        statement = f"{command} <args>" if len(args) > 1 else command
        with db_span("redis", operation=command, statement=statement, target=self._target):
            return self._client.execute_command(*args, **kwargs)

    def execute(self, *args: Any, **kwargs: Any) -> Any:
        command = str(args[0]) if args else "command"
        statement = f"{command} <args>" if len(args) > 1 else command
        with db_span("redis", operation=command, statement=statement, target=self._target):
            return self._client.execute(*args, **kwargs)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._client, name)


class _AsyncRedisProxy:
    def __init__(self, client: Any, target: Optional[str]) -> None:
        self._client = client
        self._target = target

    async def execute_command(self, *args: Any, **kwargs: Any) -> Any:
        command = str(args[0]) if args else "command"
        statement = f"{command} <args>" if len(args) > 1 else command
        with db_span("redis", operation=command, statement=statement, target=self._target):
            return await self._client.execute_command(*args, **kwargs)

    async def execute(self, *args: Any, **kwargs: Any) -> Any:
        command = str(args[0]) if args else "command"
        statement = f"{command} <args>" if len(args) > 1 else command
        with db_span("redis", operation=command, statement=statement, target=self._target):
            return await self._client.execute(*args, **kwargs)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._client, name)


def instrument_async_redis(client: Any, target: Optional[str] = None) -> Any:
    return _AsyncRedisProxy(client, target)


def _operation(statement: Optional[str]) -> str:
    if not statement:
        return "unknown"
    match = _OPERATION.match(str(statement))
    return match.group(1).upper() if match else "unknown"


def _rowcount(cursor: Any) -> int:
    value = getattr(cursor, "rowcount", -1)
    return int(value) if isinstance(value, int) else -1


def _django_alias(context: Any) -> Optional[str]:
    connection = getattr(context, "connection", None)
    alias = getattr(connection, "alias", None)
    return str(alias) if alias else None


def _mongo_statement(
    name: str,
    args: tuple[Any, ...],
    kwargs: Mapping[str, Any],
) -> str:
    parts: list[str] = [name]
    for value in args:
        if isinstance(value, Mapping):
            parts.append("{" + ", ".join(str(key) for key in value) + "}")
        else:
            parts.append("<value>")
    for key in kwargs:
        parts.append(str(key))
    return " ".join(parts)


_DBAPI_MARKER = "__strelton_dbapi__"
_SEARCH_METHODS = frozenset(
    {
        "bulk",
        "count",
        "create",
        "delete",
        "delete_by_query",
        "exists",
        "get",
        "index",
        "mget",
        "msearch",
        "scroll",
        "search",
        "update",
        "update_by_query",
    }
)


def instrument_dbapi_module(
    module: Any,
    system: str,
    target: Optional[str] = None,
) -> bool:
    connect = getattr(module, "connect", None)
    if not callable(connect) or getattr(connect, _DBAPI_MARKER, False):
        return False

    @functools.wraps(connect)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        return ConnectionProxy(connect(*args, **kwargs), system, target)

    setattr(wrapper, _DBAPI_MARKER, True)
    try:
        module.connect = wrapper
    except (AttributeError, TypeError):
        return False
    return True


def instrument_dbapi(
    module_name: str,
    system: str,
    target: Optional[str] = None,
) -> bool:
    try:
        module = importlib.import_module(module_name)
    except ImportError:
        return False
    return instrument_dbapi_module(module, system, target)


def instrument_sqlite3_module() -> bool:
    try:
        module = importlib.import_module("sqlite3")
    except ImportError:
        return False
    return instrument_dbapi_module(module, "sqlite")


def instrument_duckdb() -> bool:
    return instrument_dbapi("duckdb", "duckdb")


def instrument_clickhouse() -> bool:
    return instrument_dbapi("clickhouse_connect", "clickhouse")


def instrument_snowflake() -> bool:
    return instrument_dbapi("snowflake.connector", "snowflake")


def instrument_oracledb() -> bool:
    return instrument_dbapi("oracledb", "oracle")


def instrument_mysql() -> bool:
    return instrument_dbapi("mysql.connector", "mysql")


def instrument_mariadb() -> bool:
    return instrument_dbapi("mariadb", "mariadb")


def instrument_cockroach() -> bool:
    return instrument_dbapi("psycopg", "cockroachdb")


def instrument_tidb() -> bool:
    return instrument_dbapi("pymysql", "tidb")


def instrument_cassandra(session: Any, target: Optional[str] = None) -> Any:
    return _SearchClientProxy(session, "cassandra", target, frozenset({"execute", "execute_async"}))


def instrument_neo4j(session: Any, target: Optional[str] = None) -> Any:
    return _SearchClientProxy(
        session,
        "neo4j",
        target,
        frozenset(
            {
                "run",
                "execute_read",
                "execute_write",
                "read_transaction",
                "write_transaction",
            }
        ),
    )


def instrument_couchbase(collection: Any, target: Optional[str] = None) -> Any:
    return _SearchClientProxy(
        collection,
        "couchbase",
        target,
        frozenset({"get", "insert", "upsert", "replace", "remove", "lookup_in", "mutate_in"}),
    )


def instrument_elasticsearch(client: Any, target: Optional[str] = None) -> Any:
    return _SearchClientProxy(client, "elasticsearch", target, _SEARCH_METHODS)


def instrument_opensearch(client: Any, target: Optional[str] = None) -> Any:
    return _SearchClientProxy(client, "opensearch", target, _SEARCH_METHODS)


class _SearchClientProxy:
    def __init__(
        self,
        client: Any,
        system: str,
        target: Optional[str],
        methods: frozenset[str],
    ) -> None:
        self._client = client
        self._system = system
        self._target = target
        self._methods = methods

    def _call(self, name: str, *args: Any, **kwargs: Any) -> Any:
        statement = _search_statement(name, args, kwargs)
        with db_span(
            self._system,
            operation=name,
            statement=statement,
            target=self._target,
        ):
            return getattr(self._client, name)(*args, **kwargs)

    def __getattr__(self, name: str) -> Any:
        value = getattr(self._client, name)
        if name not in self._methods or not callable(value):
            return value

        @functools.wraps(value)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            return self._call(name, *args, **kwargs)

        return wrapper


def _search_statement(
    name: str,
    args: tuple[Any, ...],
    kwargs: Mapping[str, Any],
) -> str:
    parts: list[str] = [name]
    for value in args:
        if isinstance(value, str):
            parts.append(value[:128])
        elif isinstance(value, Mapping):
            parts.append("<body>")
        else:
            parts.append("<value>")
    for key, value in kwargs.items():
        if key in {"index", "id", "routing"} and isinstance(value, str):
            parts.append(f"{key}={value[:128]}")
    return " ".join(parts)


__all__ = [
    "AsyncConnectionProxy",
    "ConnectionProxy",
    "CursorProxy",
    "DBSpan",
    "db_span",
    "django_execute_wrapper",
    "emit_db_span",
    "instrument_async_redis",
    "instrument_asyncpg",
    "instrument_cassandra",
    "instrument_clickhouse",
    "instrument_cockroach",
    "instrument_connection",
    "instrument_couchbase",
    "instrument_dbapi",
    "instrument_dbapi_module",
    "instrument_duckdb",
    "instrument_elasticsearch",
    "instrument_mariadb",
    "instrument_mysql",
    "instrument_neo4j",
    "instrument_opensearch",
    "instrument_oracledb",
    "instrument_psycopg",
    "instrument_pymongo",
    "instrument_pymysql",
    "instrument_redis",
    "instrument_snowflake",
    "instrument_sqlalchemy",
    "instrument_sqlite3",
    "instrument_sqlite3_module",
    "instrument_tidb",
    "sanitize_statement",
    "statement_fingerprint",
]
