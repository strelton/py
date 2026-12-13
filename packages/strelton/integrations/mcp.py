from __future__ import annotations

import functools
import inspect
import time
from typing import Any, Callable, Optional

from strelton.observability.tracing import start_span

_MCP_MARKER = "__strelton_mcp__"

_CLIENT_METHODS = (
    "call_tool",
    "read_resource",
    "get_prompt",
    "list_tools",
    "list_resources",
    "list_prompts",
)
_TARGET_KEYS = ("name", "uri", "prompt", "tool_name", "resource_uri")


def _target(args: tuple[Any, ...], kwargs: dict[str, Any]) -> str:
    for key in _TARGET_KEYS:
        value = kwargs.get(key)
        if value is not None:
            return str(value)[:200]
    return str(args[0])[:200] if args else ""


def _emit(
    handler: Optional[Callable[[dict[str, Any]], Any]],
    *,
    direction: str,
    method: str,
    target: str,
    started: float,
    error: Optional[BaseException] = None,
    session_id: Optional[str] = None,
) -> None:
    if handler is None:
        return
    event = {
        "type": "mcp",
        "direction": direction,
        "method": method,
        "target": target,
        "duration_ms": round((time.perf_counter() - started) * 1000.0, 3),
        "status": "error" if error is not None else "ok",
        "error_type": type(error).__name__ if error is not None else None,
    }
    if session_id:
        event["session_id"] = str(session_id)[:200]
    handler(event)


def instrument_mcp_call(
    func: Callable[..., Any],
    *,
    method: str,
    direction: str = "client",
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    session_id: Optional[str] = None,
    target: Optional[str] = None,
) -> Callable[..., Any]:
    if inspect.iscoroutinefunction(func):

        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            resolved = target if target is not None else _target(args, kwargs)
            span = start_span(f"mcp {method} {resolved}", op=f"mcp.{direction}")
            started = time.perf_counter()
            with span:
                span.set_attribute("mcp.method", method)
                span.set_attribute("mcp.target", resolved)
                try:
                    result = await func(*args, **kwargs)
                except Exception as exc:
                    span.set_status("error", type(exc).__name__)
                    _emit(
                        handler,
                        direction=direction,
                        method=method,
                        target=resolved,
                        started=started,
                        error=exc,
                        session_id=session_id,
                    )
                    raise
                _emit(
                    handler,
                    direction=direction,
                    method=method,
                    target=resolved,
                    started=started,
                    session_id=session_id,
                )
                return result

        return async_wrapper

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        resolved = target if target is not None else _target(args, kwargs)
        span = start_span(f"mcp {method} {resolved}", op=f"mcp.{direction}")
        started = time.perf_counter()
        with span:
            span.set_attribute("mcp.method", method)
            span.set_attribute("mcp.target", resolved)
            try:
                result = func(*args, **kwargs)
            except Exception as exc:
                span.set_status("error", type(exc).__name__)
                _emit(
                    handler,
                    direction=direction,
                    method=method,
                    target=resolved,
                    started=started,
                    error=exc,
                    session_id=session_id,
                )
                raise
            _emit(
                handler,
                direction=direction,
                method=method,
                target=resolved,
                started=started,
                session_id=session_id,
            )
            return result

    return wrapper


def instrument_mcp_client(
    session: Any,
    *,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    session_id: Optional[str] = None,
) -> list[str]:
    wrapped: list[str] = []
    for method in _CLIENT_METHODS:
        original = getattr(session, method, None)
        if not callable(original) or getattr(original, _MCP_MARKER, False):
            continue
        replacement = instrument_mcp_call(
            original,
            method=method,
            direction="client",
            handler=handler,
            session_id=session_id,
        )
        setattr(replacement, _MCP_MARKER, True)
        try:
            setattr(session, method, replacement)
        except (AttributeError, TypeError):
            continue
        wrapped.append(method)
    return wrapped


class MCPServerInstrumentation:
    def __init__(self, handler: Optional[Callable[[dict[str, Any]], Any]] = None) -> None:
        self.handler = handler

    def tool(self, name: str, func: Optional[Callable[..., Any]] = None) -> Any:
        if func is None:
            return lambda target: self._wrap("tool", name, target)
        return self._wrap("tool", name, func)

    def resource(self, uri: str, func: Optional[Callable[..., Any]] = None) -> Any:
        if func is None:
            return lambda target: self._wrap("resource", uri, target)
        return self._wrap("resource", uri, func)

    def prompt(self, name: str, func: Optional[Callable[..., Any]] = None) -> Any:
        if func is None:
            return lambda target: self._wrap("prompt", name, target)
        return self._wrap("prompt", name, func)

    def _wrap(self, method: str, target: str, func: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            return instrument_mcp_call(
                lambda: func(*args, **kwargs),
                method=method,
                direction="server",
                handler=self.handler,
                target=target,
            )()

        return wrapper


__all__ = [
    "MCPServerInstrumentation",
    "instrument_mcp_call",
    "instrument_mcp_client",
]
