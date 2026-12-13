from __future__ import annotations

import functools
import inspect
import re
import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from strelton.observability.tracing import Span, start_span

_OPERATION_RE = re.compile(r"\b(query|mutation|subscription)\s+([_A-Za-z][_0-9A-Za-z]*)?")


@dataclass
class GraphQLField:
    name: str
    parent_type: str
    duration_ms: float
    status: str = "ok"


@dataclass
class GraphQLOperation:
    name: str
    operation_type: str = "query"
    fields: list[GraphQLField] = field(default_factory=list)
    status: str = "ok"

    def record_field(
        self,
        name: str,
        parent_type: str,
        duration_ms: float,
        *,
        status: str = "ok",
    ) -> None:
        self.fields.append(
            GraphQLField(
                name=str(name),
                parent_type=str(parent_type),
                duration_ms=max(0.0, float(duration_ms)),
                status=status,
            )
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "graphql",
            "operation_name": self.name,
            "operation_type": self.operation_type,
            "status": self.status,
            "fields": [
                {
                    "name": item.name,
                    "parent_type": item.parent_type,
                    "duration_ms": round(item.duration_ms, 3),
                    "status": item.status,
                }
                for item in self.fields
            ],
        }


_current_operation: ContextVar[Optional[GraphQLOperation]] = ContextVar(
    "strelton_graphql_operation", default=None
)


def current_operation() -> Optional[GraphQLOperation]:
    return _current_operation.get()


def operation_name(document: Any, default: str = "anonymous") -> str:
    text = ""
    if isinstance(document, str):
        text = document
    elif document is not None:
        text = str(getattr(document, "loc", "") or "")
        if not text:
            text = str(document)
    match = _OPERATION_RE.search(text)
    if match is not None and match.group(2):
        return match.group(2)
    return default


def operation_type(document: Any, default: str = "query") -> str:
    text = document if isinstance(document, str) else str(document or "")
    match = _OPERATION_RE.search(text)
    return match.group(1) if match is not None else default


@contextmanager
def graphql_operation(
    name: str,
    *,
    op_type: str = "query",
    attributes: Optional[dict[str, Any]] = None,
) -> Iterator[GraphQLOperation]:
    operation = GraphQLOperation(name=str(name), operation_type=op_type)
    span: Span = start_span(f"graphql {name}", op="graphql", attributes=attributes)
    token = _current_operation.set(operation)
    try:
        with span:
            yield operation
            span.set_attribute("graphql.operation.name", operation.name)
            span.set_attribute("graphql.operation.type", operation.operation_type)
            span.set_attribute("graphql.fields", len(operation.fields))
            if operation.status == "error":
                span.set_status("error")
    finally:
        _current_operation.reset(token)


def instrument_resolver(
    func: Callable[..., Any],
    *,
    field_name: Optional[str] = None,
    parent_type: str = "",
) -> Callable[..., Any]:
    name = field_name or str(getattr(func, "__name__", "resolver"))
    if inspect.iscoroutinefunction(func):

        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            started = time.perf_counter()
            try:
                result = await func(*args, **kwargs)
            except Exception:
                _record(name, parent_type, started, "error")
                raise
            _record(name, parent_type, started, "ok")
            return result

        return async_wrapper

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        started = time.perf_counter()
        try:
            result = func(*args, **kwargs)
        except Exception:
            _record(name, parent_type, started, "error")
            raise
        _record(name, parent_type, started, "ok")
        return result

    return wrapper


def _record(name: str, parent_type: str, started: float, status: str) -> None:
    operation = _current_operation.get()
    if operation is None:
        return
    operation.record_field(
        name,
        parent_type,
        (time.perf_counter() - started) * 1000.0,
        status=status,
    )


def instrument_graphql_execute(
    execute: Callable[..., Any],
    *,
    name: Optional[str] = None,
) -> Callable[..., Any]:
    if inspect.iscoroutinefunction(execute):

        @functools.wraps(execute)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            document = _document(args, kwargs)
            operation = name or operation_name(document)
            with graphql_operation(operation, op_type=operation_type(document)):
                result = await execute(*args, **kwargs)
                _mark_errors(result)
                return result

        return async_wrapper

    @functools.wraps(execute)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        document = _document(args, kwargs)
        operation = name or operation_name(document)
        with graphql_operation(operation, op_type=operation_type(document)):
            result = execute(*args, **kwargs)
            _mark_errors(result)
            return result

    return wrapper


def _document(args: tuple[Any, ...], kwargs: dict[str, Any]) -> Any:
    for key in ("query", "document", "source"):
        if key in kwargs:
            return kwargs[key]
    return args[0] if args else ""


def _mark_errors(result: Any) -> None:
    errors = getattr(result, "errors", None)
    if errors:
        operation = _current_operation.get()
        if operation is not None:
            operation.status = "error"


__all__ = [
    "GraphQLField",
    "GraphQLOperation",
    "current_operation",
    "graphql_operation",
    "instrument_graphql_execute",
    "instrument_resolver",
    "operation_name",
    "operation_type",
]
