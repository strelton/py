import functools
import inspect
import os
import time
from collections.abc import Mapping
from typing import Any, Callable, Optional

_MODULE_START = time.monotonic()
_COLD = True
_MAX_TEXT = 200


def is_lambda(env: Optional[Mapping[str, str]] = None) -> bool:
    values = os.environ if env is None else env
    return bool(
        values.get("AWS_LAMBDA_FUNCTION_NAME")
        or values.get("AWS_LAMBDA_RUNTIME_API")
        or values.get("LAMBDA_TASK_ROOT")
    )


def is_azure_function(env: Optional[Mapping[str, str]] = None) -> bool:
    values = os.environ if env is None else env
    return bool(values.get("FUNCTIONS_WORKER_RUNTIME") or values.get("AzureWebJobsStorage"))


def flush_azure(timeout: Optional[float] = 2.0) -> bool:
    import strelton

    try:
        return bool(strelton.flush(timeout))
    except Exception:
        return False


def azure_function_handler(
    function: Optional[Callable[..., Any]] = None,
    *,
    flush_timeout: Optional[float] = 2.0,
) -> Any:
    def decorate(target: Callable[..., Any]) -> Callable[..., Any]:
        if inspect.iscoroutinefunction(target):

            @functools.wraps(target)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                _before_azure_invocation(args, kwargs)
                try:
                    return await target(*args, **kwargs)
                except BaseException as exc:
                    _capture(exc)
                    raise
                finally:
                    flush_azure(flush_timeout)

            return async_wrapper

        @functools.wraps(target)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            _before_azure_invocation(args, kwargs)
            try:
                return target(*args, **kwargs)
            except BaseException as exc:
                _capture(exc)
                raise
            finally:
                flush_azure(flush_timeout)

        return wrapper

    if function is None:
        return decorate
    return decorate(function)


def flush_lambda(timeout: Optional[float] = 2.0) -> bool:
    import strelton

    try:
        return bool(strelton.flush(timeout))
    except Exception:
        return False


def lambda_handler(
    function: Optional[Callable[..., Any]] = None,
    *,
    flush_timeout: Optional[float] = 2.0,
) -> Any:
    def decorate(target: Callable[..., Any]) -> Callable[..., Any]:
        if inspect.iscoroutinefunction(target):

            @functools.wraps(target)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                _before_invocation(args, kwargs)
                try:
                    return await target(*args, **kwargs)
                except BaseException as exc:
                    _capture(exc)
                    raise
                finally:
                    flush_lambda(flush_timeout)

            return async_wrapper

        @functools.wraps(target)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            _before_invocation(args, kwargs)
            try:
                return target(*args, **kwargs)
            except BaseException as exc:
                _capture(exc)
                raise
            finally:
                flush_lambda(flush_timeout)

        return wrapper

    if function is None:
        return decorate
    return decorate(function)


def _before_invocation(args: tuple[Any, ...], kwargs: dict[str, Any]) -> None:
    global _COLD
    if not _COLD:
        return
    _COLD = False
    context = kwargs.get("context")
    if context is None and len(args) > 1:
        context = args[1]
    _capture_cold_start(context, runtime="aws_lambda")


def _before_azure_invocation(args: tuple[Any, ...], kwargs: dict[str, Any]) -> None:
    global _COLD
    if not _COLD:
        return
    _COLD = False
    context = kwargs.get("context")
    if context is None and len(args) > 1:
        context = args[1]
    _capture_cold_start(context, runtime="azure_functions")


def _capture_cold_start(context: Any, runtime: str = "aws_lambda") -> None:
    import strelton

    event: dict[str, Any] = {
        "type": "lambda_cold_start",
        "event_type": "job",
        "check_in_id": _function_name(),
        "status": "ok",
        "runtime": runtime,
        "module_ms": round((time.monotonic() - _MODULE_START) * 1000.0, 3),
    }
    event.update(_context_fields(context))
    try:
        strelton.capture_event(event)
    except Exception:
        return


def _capture(exc: BaseException) -> None:
    import strelton

    try:
        strelton.capture_exception(exc)
    except Exception:
        return


def _function_name() -> str:
    value = os.environ.get("AWS_LAMBDA_FUNCTION_NAME", "")
    return _text(value) or "lambda"


def _context_fields(context: Any) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    for name in (
        "function_name",
        "function_version",
        "invoked_function_arn",
        "request_id",
        "memory_limit_in_mb",
        "invocation_id",
    ):
        value = getattr(context, name, None)
        if isinstance(value, (str, int)) and not isinstance(value, bool):
            text = _text(str(value))
            if text:
                fields[name] = text
    return fields


def _text(value: str) -> str:
    return value.strip()[:_MAX_TEXT]


__all__ = [
    "azure_function_handler",
    "flush_azure",
    "flush_lambda",
    "is_azure_function",
    "is_lambda",
    "lambda_handler",
]
