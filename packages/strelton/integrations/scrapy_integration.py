from __future__ import annotations

import functools
import inspect
import time
from collections.abc import Iterable
from typing import Any, Callable, Optional

from strelton.observability.tracing import start_span


def _emit(
    handler: Optional[Callable[[dict[str, Any]], Any]],
    *,
    spider: str,
    callback: str,
    started: float,
    items: int,
    error: Optional[BaseException] = None,
) -> None:
    if handler is None:
        return
    handler(
        {
            "type": "scrapy",
            "spider": spider,
            "callback": callback,
            "items": items,
            "duration_ms": round((time.perf_counter() - started) * 1000.0, 3),
            "status": "error" if error is not None else "ok",
            "error_type": type(error).__name__ if error is not None else None,
        }
    )


def instrument_scrapy_callback(
    func: Callable[..., Any],
    *,
    spider_name: str = "",
    handler: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> Callable[..., Any]:
    callback = str(getattr(func, "__name__", "callback"))

    if inspect.iscoroutinefunction(func):

        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            span = start_span(f"scrapy {spider_name} {callback}", op="scrapy")
            started = time.perf_counter()
            with span:
                span.set_attribute("scrapy.spider", spider_name)
                span.set_attribute("scrapy.callback", callback)
                try:
                    result = await func(*args, **kwargs)
                except Exception as exc:
                    span.set_status("error", type(exc).__name__)
                    _emit(
                        handler,
                        spider=spider_name,
                        callback=callback,
                        started=started,
                        items=0,
                        error=exc,
                    )
                    raise
                count = len(result) if isinstance(result, (list, tuple)) else 0
                span.set_attribute("scrapy.items", count)
                _emit(
                    handler,
                    spider=spider_name,
                    callback=callback,
                    started=started,
                    items=count,
                )
                return result

        return async_wrapper

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        span = start_span(f"scrapy {spider_name} {callback}", op="scrapy")
        started = time.perf_counter()
        with span:
            span.set_attribute("scrapy.spider", spider_name)
            span.set_attribute("scrapy.callback", callback)
            try:
                result = func(*args, **kwargs)
            except Exception as exc:
                span.set_status("error", type(exc).__name__)
                _emit(
                    handler,
                    spider=spider_name,
                    callback=callback,
                    started=started,
                    items=0,
                    error=exc,
                )
                raise
            count = len(result) if isinstance(result, (list, tuple)) else 0
            span.set_attribute("scrapy.items", count)
            _emit(
                handler,
                spider=spider_name,
                callback=callback,
                started=started,
                items=count,
            )
            return result

    return wrapper


class ScrapyMiddleware:
    def __init__(self, handler: Optional[Callable[[dict[str, Any]], Any]] = None) -> None:
        self.handler = handler

    @classmethod
    def from_crawler(cls, crawler: Any) -> ScrapyMiddleware:
        return cls()

    def process_spider_output(self, response: Any, result: Iterable[Any], spider: Any) -> Any:
        spider_name = str(getattr(spider, "name", ""))
        yield from result
        if self.handler is not None:
            self.handler(
                {
                    "type": "scrapy",
                    "spider": spider_name,
                    "callback": "process_spider_output",
                    "status": "ok",
                }
            )


__all__ = ["ScrapyMiddleware", "instrument_scrapy_callback"]
