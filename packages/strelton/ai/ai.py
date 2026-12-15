from __future__ import annotations

import contextlib
import functools
import inspect
import sys
import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Callable, Optional

from strelton.core.import_hook import register_import_callback
from strelton.core.redaction import redact
from strelton.observability.tracing import start_span

_AI_MARKER = "__strelton_ai__"

_AI_CLASS_PATHS = {
    "anthropic.resources.messages": (
        ("Messages", ("create",)),
        ("AsyncMessages", ("create",)),
    ),
    "vllm": (
        ("LLM", ("generate", "chat")),
    ),
}
_AI_MODULES = {
    "openai": ("openai",),
    "google": ("google.generativeai",),
    "cohere": ("cohere",),
    "groq": ("groq",),
    "litellm": ("litellm",),
    "ollama": ("ollama",),
    "anthropic": ("anthropic.resources.messages",),
    "mistral": ("mistralai",),
    "together": ("together",),
    "fireworks": ("fireworks",),
    "vllm": ("vllm",),
}
_DEFAULT_PATHS = {
    "openai": ("chat.completions.create", "responses.create", "embeddings.create"),
    "azure": ("chat.completions.create", "responses.create"),
    "anthropic": ("messages.create", "completions.create"),
    "google": ("models.generate_content", "models.generate_content_async"),
    "mistral": ("chat.complete", "chat.stream"),
    "cohere": ("chat", "generate"),
    "bedrock": ("invoke_model",),
    "ollama": ("chat", "generate"),
    "groq": ("chat.completions.create",),
    "huggingface": ("text_generation",),
    "litellm": ("completion", "acompletion"),
    "together": ("chat.completions.create", "completions.create", "embeddings.create"),
    "fireworks": ("chat.completions.create", "embeddings.create"),
    "vllm": ("generate", "chat"),
}


@dataclass(frozen=True)
class Price:
    input_per_million: float
    output_per_million: float


_DEFAULT_PRICES = {
    ("openai", "gpt-4o"): Price(2.5, 10.0),
    ("openai", "gpt-4o-mini"): Price(0.15, 0.6),
    ("openai", "gpt-4.1"): Price(2.0, 8.0),
    ("openai", "gpt-4.1-mini"): Price(0.4, 1.6),
    ("openai", "gpt-4.1-nano"): Price(0.1, 0.4),
    ("openai", "o1"): Price(15.0, 60.0),
    ("openai", "o3-mini"): Price(1.1, 4.4),
    ("openai", "text-embedding-3-small"): Price(0.02, 0.0),
    ("openai", "text-embedding-3-large"): Price(0.13, 0.0),
    ("anthropic", "claude-3-5-sonnet"): Price(3.0, 15.0),
    ("anthropic", "claude-3-5-haiku"): Price(0.8, 4.0),
    ("anthropic", "claude-3-opus"): Price(15.0, 75.0),
    ("anthropic", "claude-sonnet-4"): Price(3.0, 15.0),
    ("anthropic", "claude-opus-4"): Price(15.0, 75.0),
    ("google", "gemini-1.5-pro"): Price(1.25, 5.0),
    ("google", "gemini-1.5-flash"): Price(0.075, 0.3),
    ("google", "gemini-2.0-flash"): Price(0.1, 0.4),
    ("mistral", "mistral-large-latest"): Price(2.0, 6.0),
    ("mistral", "mistral-small-latest"): Price(0.2, 0.6),
    ("cohere", "command-r"): Price(0.15, 0.6),
    ("cohere", "command-r-plus"): Price(2.5, 10.0),
}


class PriceTable:
    def __init__(self, prices: Optional[dict[tuple[str, str], Price]] = None) -> None:
        self._prices = dict(prices or {})

    @classmethod
    def with_defaults(cls) -> PriceTable:
        return cls(_DEFAULT_PRICES)

    def set(self, provider: str, model: str, price: Price) -> None:
        self._prices[(provider.lower(), model)] = price

    def estimate(
        self,
        provider: str,
        model: str,
        input_tokens: Optional[int],
        output_tokens: Optional[int],
    ) -> Optional[float]:
        normalized = provider.lower()
        price = self._prices.get((normalized, model))
        if price is None:
            matches = [
                (key, value)
                for key, value in self._prices.items()
                if key[0] == normalized and model.startswith(key[1])
            ]
            if matches:
                price = max(matches, key=lambda item: len(item[0][1]))[1]
        if price is None:
            return None
        total = (input_tokens or 0) * price.input_per_million
        total += (output_tokens or 0) * price.output_per_million
        return round(total / 1_000_000.0, 8)


@dataclass(frozen=True)
class ContentPolicy:
    enabled: bool = False
    fields: tuple[str, ...] = ("prompt", "completion")
    max_chars: int = 256


def _get(value: Any, *keys: str) -> Any:
    for key in keys:
        try:
            if isinstance(value, dict) and key in value:
                return value[key]
            result = getattr(value, key, None)
        except Exception:
            continue
        if result is not None:
            return result
    return None


def _int(value: Any) -> Optional[int]:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _usage(response: Any) -> dict[str, Optional[int]]:
    usage = _get(response, "usage", "usage_metadata", "token_usage")
    billed = _get(usage, "billed_units")
    details = _get(usage, "completion_tokens_details")
    return {
        "input_tokens": _int(
            _get(usage, "input_tokens", "prompt_tokens", "prompt_token_count")
            or _get(billed, "input_tokens")
        ),
        "output_tokens": _int(
            _get(usage, "output_tokens", "completion_tokens", "candidates_token_count")
            or _get(billed, "output_tokens")
        ),
        "cached_tokens": _int(
            _get(usage, "cached_tokens", "cache_read_input_tokens", "cached_content_token_count")
        ),
        "reasoning_tokens": _int(
            _get(usage, "reasoning_tokens", "thoughts_token_count")
            or _get(details, "reasoning_tokens")
        ),
    }


def _model(response: Any, kwargs: dict[str, Any]) -> str:
    try:
        value = kwargs.get("model") or _get(
            response, "model", "model_name", "model_id"
        )
        return str(value or "unknown")
    except Exception:
        return "unknown"


def _finish_reason(response: Any) -> Optional[str]:
    try:
        choices = _get(response, "choices")
        if isinstance(choices, (list, tuple)) and choices:
            reason = _get(choices[0], "finish_reason", "stop_reason")
            if reason:
                return str(reason)
        candidates = _get(response, "candidates")
        if isinstance(candidates, (list, tuple)) and candidates:
            reason = _get(candidates[0], "finish_reason", "stop_reason")
            if reason:
                return str(reason)
        reason = _get(response, "stop_reason", "finish_reason")
        return str(reason) if reason else None
    except Exception:
        return None


def _content(value: Any, limit: int) -> str:
    try:
        text = str(redact(str(value)))
    except Exception:
        return ""
    return text[:limit] + ("...[truncated]" if len(text) > limit else "")


def _request_content(args: tuple[Any, ...], kwargs: dict[str, Any]) -> Any:
    for key in ("input", "messages", "prompt", "contents"):
        if key in kwargs:
            return kwargs[key]
    return args[0] if args else None


def _response_content(response: Any) -> Any:
    try:
        content = _get(response, "content")
        if isinstance(content, (list, tuple)):
            parts = [_get(block, "text") for block in content]
            joined = "".join(str(part) for part in parts if part is not None)
            if joined:
                return joined
        candidates = _get(response, "candidates")
        if isinstance(candidates, (list, tuple)) and candidates:
            candidate_content = _get(candidates[0], "content")
            parts = _get(candidate_content, "parts")
            if isinstance(parts, (list, tuple)):
                joined = "".join(
                    str(part)
                    for part in (_get(item, "text") for item in parts)
                    if part is not None
                )
                if joined:
                    return joined
        text = _get(response, "output_text", "text", "content")
        if text is not None:
            return text
        choices = _get(response, "choices")
        if isinstance(choices, (list, tuple)) and choices:
            message = _get(choices[0], "message")
            return _get(message, "content") if message is not None else None
    except Exception:
        return None
    return None


def _stream_like(result: Any) -> bool:
    if isinstance(result, (str, bytes, bytearray, dict, list, tuple)):
        return False
    try:
        return hasattr(result, "__iter__") or hasattr(result, "__aiter__")
    except Exception:
        return False


def _operation(path: str) -> str:
    if "embedding" in path:
        return "embeddings"
    if "response" in path:
        return "responses"
    if "chat" in path or "message" in path or "completion" in path:
        return "chat"
    return path.rsplit(".", 1)[-1]


class _AIStream:
    def __init__(
        self,
        stream: Any,
        span: Any,
        started: float,
        finalize: Callable[..., None],
    ) -> None:
        self._stream = stream
        try:
            self._iterator = iter(stream) if hasattr(stream, "__iter__") else None
        except Exception:
            self._iterator = None
        try:
            self._async_iterator = (
                stream.__aiter__() if hasattr(stream, "__aiter__") else None
            )
        except Exception:
            self._async_iterator = None
        self._span = span
        self._started = started
        self._finalize = finalize
        self._first: Optional[float] = None
        self._count = 0
        self._done = False

    def __iter__(self) -> _AIStream:
        return self

    def __next__(self) -> Any:
        try:
            chunk = next(self._iterator) if self._iterator is not None else next(self._stream)
        except StopIteration:
            self._finish()
            raise
        except BaseException as exc:
            self._finish(exc)
            raise
        self._observe()
        return chunk

    def __aiter__(self) -> _AIStream:
        return self

    async def __anext__(self) -> Any:
        try:
            if self._async_iterator is not None:
                chunk = await self._async_iterator.__anext__()
            else:
                chunk = await self._stream.__anext__()
        except StopAsyncIteration:
            self._finish()
            raise
        except BaseException as exc:
            self._finish(exc)
            raise
        self._observe()
        return chunk

    def close(self) -> None:
        error: Optional[BaseException] = None
        try:
            close = getattr(self._iterator, "close", None)
            if not callable(close):
                close = getattr(self._stream, "close", None)
            if callable(close):
                close()
        except BaseException as exc:
            error = exc
            raise
        finally:
            self._finish(error)

    async def aclose(self) -> None:
        error: Optional[BaseException] = None
        try:
            aclose = getattr(self._async_iterator, "aclose", None)
            if not callable(aclose):
                aclose = getattr(self._stream, "aclose", None)
            if callable(aclose):
                await aclose()
            else:
                close = getattr(self._stream, "close", None)
                if callable(close):
                    close()
        except BaseException as exc:
            error = exc
            raise
        finally:
            self._finish(error)

    def _observe(self) -> None:
        self._count += 1
        if self._first is None:
            self._first = (time.perf_counter() - self._started) * 1000.0

    def _finish(self, error: Optional[BaseException] = None) -> None:
        if self._done:
            return
        self._done = True
        try:
            self._finalize(None, self._first, self._count, error)
        except Exception:
            pass
        finally:
            self._span.finish()


def _finalize(
    span: Any,
    provider: str,
    path: str,
    model: str,
    started: float,
    usage: dict[str, Optional[int]],
    finish_reason: Optional[str],
    *,
    error: Optional[BaseException] = None,
    ttft_ms: Optional[float] = None,
    chunks: int = 0,
    price_table: Optional[PriceTable] = None,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    request_content: Any = None,
    response_content: Any = None,
    content_policy: ContentPolicy = ContentPolicy(),
) -> dict[str, Any]:
    duration_ms = round((time.perf_counter() - started) * 1000.0, 3)
    cost = None
    if price_table is not None:
        try:
            cost = price_table.estimate(
                provider, model, usage.get("input_tokens"), usage.get("output_tokens")
            )
        except Exception:
            cost = None
    event: dict[str, Any] = {
        "type": "ai",
        "provider": provider,
        "model": model,
        "operation": _operation(path),
        "duration_ms": duration_ms,
        "time_to_first_token_ms": round(ttft_ms, 3) if ttft_ms is not None else None,
        "chunks": chunks,
        "finish_reason": finish_reason,
        "status": "error" if error is not None else "ok",
        "error_type": type(error).__name__ if error is not None else None,
        "estimated_cost": cost,
        **usage,
    }
    if content_policy.enabled:
        try:
            if "prompt" in content_policy.fields and request_content is not None:
                event["prompt"] = _content(request_content, content_policy.max_chars)
            if "completion" in content_policy.fields and response_content is not None:
                event["completion"] = _content(
                    response_content, content_policy.max_chars
                )
        except Exception:
            pass
    try:
        span.set_attribute("gen_ai.system", provider)
        span.set_attribute("gen_ai.request.model", model)
        span.set_attribute("gen_ai.operation.name", event["operation"])
        span.set_attribute("gen_ai.usage.input_tokens", usage.get("input_tokens") or 0)
        span.set_attribute(
            "gen_ai.usage.output_tokens", usage.get("output_tokens") or 0
        )
        if cost is not None:
            span.set_attribute("strelton.ai.estimated_cost", cost)
        if error is not None:
            span.set_status("error", type(error).__name__)
    except Exception:
        pass
    if handler is not None:
        with contextlib.suppress(Exception):
            handler(event)
    return event


def instrument_ai_call(
    func: Callable[..., Any],
    *,
    provider: str,
    path: str = "call",
    price_table: Optional[PriceTable] = None,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    content_policy: ContentPolicy = ContentPolicy(),
) -> Callable[..., Any]:
    if inspect.iscoroutinefunction(func):

        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            span = start_span(f"ai {kwargs.get('model', 'unknown')}", op="ai")
            started = time.perf_counter()
            try:
                span.__enter__()
                result = await func(*args, **kwargs)
            except Exception as exc:
                _finalize(
                    span,
                    provider,
                    path,
                    str(kwargs.get("model") or "unknown"),
                    started,
                    _usage(None),
                    None,
                    error=exc,
                    price_table=price_table,
                    handler=handler,
                    content_policy=content_policy,
                )
                span.__exit__(type(exc), exc, None)
                raise
            if _stream_like(result) and hasattr(result, "__aiter__"):
                def finish(
                    _: Any,
                    ttft: Optional[float],
                    chunks: int,
                    error: Optional[BaseException] = None,
                ) -> None:
                    _finalize(
                        span,
                        provider,
                        path,
                        str(kwargs.get("model") or "unknown"),
                        started,
                        _usage(None),
                        None,
                        error=error,
                        ttft_ms=ttft,
                        chunks=chunks,
                        price_table=price_table,
                        handler=handler,
                        content_policy=content_policy,
                    )

                return _AIStream(result, span, started, finish)
            _finalize(
                span,
                provider,
                path,
                _model(result, kwargs),
                started,
                _usage(result),
                _finish_reason(result),
                price_table=price_table,
                handler=handler,
                request_content=_request_content(args, kwargs),
                response_content=_response_content(result),
                content_policy=content_policy,
            )
            span.__exit__(None, None, None)
            return result

        return async_wrapper

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        span = start_span(f"ai {kwargs.get('model', 'unknown')}", op="ai")
        started = time.perf_counter()
        try:
            span.__enter__()
            result = func(*args, **kwargs)
        except Exception as exc:
            _finalize(
                span,
                provider,
                path,
                str(kwargs.get("model") or "unknown"),
                started,
                _usage(None),
                None,
                error=exc,
                price_table=price_table,
                handler=handler,
                content_policy=content_policy,
            )
            span.__exit__(type(exc), exc, None)
            raise
        if _stream_like(result):
            def finish(
                _: Any,
                ttft: Optional[float],
                chunks: int,
                error: Optional[BaseException] = None,
            ) -> None:
                _finalize(
                    span,
                    provider,
                    path,
                    str(kwargs.get("model") or "unknown"),
                    started,
                    _usage(None),
                    None,
                    error=error,
                    ttft_ms=ttft,
                    chunks=chunks,
                    price_table=price_table,
                    handler=handler,
                    content_policy=content_policy,
                )

            return _AIStream(result, span, started, finish)
        _finalize(
            span,
            provider,
            path,
            _model(result, kwargs),
            started,
            _usage(result),
            _finish_reason(result),
            price_table=price_table,
            handler=handler,
            request_content=_request_content(args, kwargs),
            response_content=_response_content(result),
            content_policy=content_policy,
        )
        span.__exit__(None, None, None)
        return result

    return wrapper


def _resolve(owner: Any, path: str) -> tuple[Any, str]:
    parts = path.split(".")
    current = owner
    for part in parts[:-1]:
        current = getattr(current, part, None)
        if current is None:
            raise AttributeError(path)
    return current, parts[-1]


def instrument_ai_client(
    client: Any,
    provider: str = "openai",
    *,
    paths: Optional[tuple[str, ...]] = None,
    price_table: Optional[PriceTable] = None,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
    content_policy: ContentPolicy = ContentPolicy(),
) -> list[str]:
    wrapped: list[str] = []
    for path in paths or _DEFAULT_PATHS.get(provider, ()):
        try:
            owner, name = _resolve(client, path)
        except AttributeError:
            continue
        original = getattr(owner, name, None)
        if not callable(original) or getattr(original, _AI_MARKER, False):
            continue
        replacement = instrument_ai_call(
            original,
            provider=provider,
            path=path,
            price_table=price_table,
            handler=handler,
            content_policy=content_policy,
        )
        setattr(replacement, _AI_MARKER, True)
        try:
            setattr(owner, name, replacement)
        except (AttributeError, TypeError):
            continue
        wrapped.append(path)
    return wrapped


def _on_ai_import(name: str) -> None:
    root = name.split(".", 1)[0]
    roots = {
        module.split(".", 1)[0]
        for names in _AI_MODULES.values()
        for module in names
    }
    if root in roots:
        instrument_ai_modules()


def instrument_ai_modules(
    modules: Optional[Mapping[str, Any]] = None,
    *,
    price_table: Optional[PriceTable] = None,
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> list[str]:
    register_import_callback(_on_ai_import)
    wrapped: list[str] = []
    for provider, names in _AI_MODULES.items():
        for name in names:
            module = modules.get(name) if modules is not None else sys.modules.get(name)
            if module is None:
                continue
            wrapped.extend(
                instrument_ai_client(
                    module,
                    provider,
                    price_table=price_table,
                    handler=handler,
                )
            )
            for class_name, paths in _AI_CLASS_PATHS.get(name, ()):
                target = getattr(module, class_name, None)
                if target is not None:
                    wrapped.extend(
                        instrument_ai_client(
                            target,
                            provider,
                            paths=paths,
                            price_table=price_table,
                            handler=handler,
                        )
                    )
    return wrapped


__all__ = [
    "ContentPolicy",
    "Price",
    "PriceTable",
    "instrument_ai_call",
    "instrument_ai_client",
    "instrument_ai_modules",
]
