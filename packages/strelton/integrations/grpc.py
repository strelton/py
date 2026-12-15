from __future__ import annotations

import copy
import dataclasses
import functools
import inspect
from typing import Any, Callable, Optional

from strelton.core.scopes import isolation
from strelton.observability.tracing import (
    continue_trace,
    propagation_headers,
    start_span,
    start_transaction,
)


def _metadata_dict(metadata: Any) -> dict[str, str]:
    result: dict[str, str] = {}
    if isinstance(metadata, dict):
        return {str(key).lower(): str(value) for key, value in metadata.items()}
    for item in metadata or ():
        if isinstance(item, (tuple, list)) and len(item) == 2:
            result.setdefault(str(item[0]).lower(), str(item[1]))
    return result


def _merge_metadata(metadata: Any, extra: dict[str, str]) -> tuple[tuple[str, str], ...]:
    merged = [(str(key), str(value)) for key, value in _metadata_dict(metadata).items()]
    merged.extend(extra.items())
    return tuple(merged)


def _replace_details(details: Any, metadata: Any) -> Any:
    try:
        return dataclasses.replace(details, metadata=metadata)
    except (TypeError, ValueError):
        clone = copy.copy(details)
        try:
            clone.metadata = metadata
        except Exception:
            return details
        return clone


def _status_code(response: Any) -> Optional[int]:
    code = getattr(response, "code", None)
    if callable(code):
        try:
            code = code()
        except Exception:
            code = None
    if code is None:
        return None
    value = getattr(code, "value", code)
    try:
        return int(value[0]) if isinstance(value, tuple) else int(value)
    except (TypeError, ValueError):
        return None


class GrpcClientInterceptor:
    def intercept_unary_unary(
        self,
        continuation: Callable[..., Any],
        client_call_details: Any,
        request: Any,
    ) -> Any:
        method = str(getattr(client_call_details, "method", "unknown"))
        span = start_span(f"rpc {method}", op="rpc.client")
        metadata = _merge_metadata(
            getattr(client_call_details, "metadata", ()),
            propagation_headers(span),
        )
        details = _replace_details(client_call_details, metadata)
        span.__enter__()
        try:
            response = continuation(details, request)
        except Exception as exc:
            span.set_status("error", type(exc).__name__)
            span.finish()
            raise
        if inspect.isawaitable(response):

            async def await_response() -> Any:
                try:
                    result = await response
                    _finish_client_span(span, method, result)
                    return result
                except Exception as exc:
                    span.set_status("error", type(exc).__name__)
                    raise
                finally:
                    span.finish()

            return await_response()
        try:
            _finish_client_span(span, method, response)
            return response
        finally:
            span.finish()


def _finish_client_span(span: Any, method: str, response: Any) -> None:
    status = _status_code(response)
    span.set_attribute("rpc.system", "grpc")
    span.set_attribute("rpc.method", method)
    if status not in (None, 0):
        span.set_status("error", f"grpc status {status}")


class GrpcServerInterceptor:
    def intercept_service(
        self,
        continuation: Callable[..., Any],
        handler_call_details: Any,
    ) -> Any:
        handler = continuation(handler_call_details)
        if handler is None:
            return None
        method = str(getattr(handler_call_details, "method", "unknown"))
        metadata = _metadata_dict(getattr(handler_call_details, "metadata", ()))
        context = continue_trace(metadata)
        for kind in ("unary_unary", "unary_stream", "stream_unary", "stream_stream"):
            behavior = getattr(handler, kind, None)
            if behavior is None:
                continue
            wrapped = _wrap_behavior(kind, behavior, method, context)
            clone = copy.copy(handler)
            try:
                setattr(clone, kind, wrapped)
            except Exception:
                return handler
            return clone
        return handler


def _wrap_behavior(
    kind: str,
    behavior: Callable[..., Any],
    method: str,
    context: Any,
) -> Callable[..., Any]:
    if kind == "unary_unary":
        if inspect.iscoroutinefunction(behavior):

            @functools.wraps(behavior)
            async def unary_unary_async(request: Any, grpc_context: Any) -> Any:
                with isolation(), _server_span(method, context):
                    return await behavior(request, grpc_context)

            return unary_unary_async

        @functools.wraps(behavior)
        def unary_unary(request: Any, grpc_context: Any) -> Any:
            with isolation(), _server_span(method, context):
                return behavior(request, grpc_context)

        return unary_unary

    if kind == "unary_stream":
        if inspect.isasyncgenfunction(behavior):

            @functools.wraps(behavior)
            async def unary_stream_async(request: Any, grpc_context: Any) -> Any:
                with isolation(), _server_span(method, context):
                    async for item in behavior(request, grpc_context):
                        yield item

            return unary_stream_async

        @functools.wraps(behavior)
        def unary_stream(request: Any, grpc_context: Any) -> Any:
            with isolation(), _server_span(method, context):
                yield from behavior(request, grpc_context)

        return unary_stream

    if kind == "stream_unary":
        if inspect.iscoroutinefunction(behavior):

            @functools.wraps(behavior)
            async def stream_unary_async(
                request_iterator: Any, grpc_context: Any
            ) -> Any:
                with isolation(), _server_span(method, context):
                    return await behavior(request_iterator, grpc_context)

            return stream_unary_async

        @functools.wraps(behavior)
        def stream_unary(request_iterator: Any, grpc_context: Any) -> Any:
            with isolation(), _server_span(method, context):
                return behavior(request_iterator, grpc_context)

        return stream_unary

    if inspect.isasyncgenfunction(behavior):

        @functools.wraps(behavior)
        async def stream_stream_async(
            request_iterator: Any, grpc_context: Any
        ) -> Any:
            with isolation(), _server_span(method, context):
                async for item in behavior(request_iterator, grpc_context):
                    yield item

        return stream_stream_async

    @functools.wraps(behavior)
    def stream_stream(request_iterator: Any, grpc_context: Any) -> Any:
        with isolation(), _server_span(method, context):
            yield from behavior(request_iterator, grpc_context)

    return stream_stream


def _server_span(method: str, context: Any) -> Any:
    span = start_transaction(f"rpc {method}", op="rpc.server", trace_context=context)
    span.set_attribute("rpc.system", "grpc")
    span.set_attribute("rpc.method", method)
    return span


__all__ = ["GrpcClientInterceptor", "GrpcServerInterceptor"]
