from __future__ import annotations

import sys
import threading
from typing import Any, Optional

from strelton.core.import_hook import register_import_callback

_LOCK = threading.Lock()
_DONE: set[str] = set()
_DISABLED: set[str] = set()
_HANDLER: Optional[Any] = None
_TRACING: Optional[bool] = None


def install_framework_auto(
    *,
    handler: Optional[Any] = None,
    tracing: Optional[bool] = None,
    disabled: Any = (),
    enabled: bool = True,
) -> None:
    global _HANDLER, _TRACING, _DISABLED
    if not enabled:
        return
    _HANDLER = handler
    _TRACING = tracing
    _DISABLED = {str(name).lower() for name in (disabled or ())}
    register_import_callback(_on_import)
    for name in ("django", "flask", "fastapi", "starlette", "celery", "sqlalchemy"):
        if name in sys.modules:
            _on_import(name)


def _on_import(name: str) -> None:
    root = name.split(".", 1)[0].lower()
    if root in _DISABLED or root in _DONE:
        return
    installer = _INSTALLERS.get(root)
    if installer is None:
        return
    with _LOCK:
        if root in _DONE:
            return
        _DONE.add(root)
    try:
        installer()
    except Exception:
        with _LOCK:
            _DONE.discard(root)


def _install_django() -> None:
    import django.core.asgi as django_asgi
    import django.core.wsgi as django_wsgi

    from .frameworks import ASGIMiddleware, WSGIMiddleware, install_django

    def _wrap(factory: Any, middleware: Any, framework: str) -> Any:
        if getattr(factory, "_strelton_auto", False):
            return factory

        def _factory(*args: Any, **kwargs: Any) -> Any:
            install_django()
            return middleware(
                factory(*args, **kwargs),
                handler=_HANDLER,
                framework=framework,
                tracing=_TRACING,
            )

        _factory._strelton_auto = True
        return _factory

    django_wsgi.get_wsgi_application = _wrap(
        django_wsgi.get_wsgi_application, WSGIMiddleware, "django"
    )
    django_asgi.get_asgi_application = _wrap(
        django_asgi.get_asgi_application, ASGIMiddleware, "django"
    )


def _install_flask() -> None:
    from flask import Flask

    from .frameworks import WSGIMiddleware, install_flask

    original = Flask.wsgi_app
    if getattr(original, "_strelton_auto", False):
        return

    def wsgi_app(self: Any, environ: Any, start_response: Any) -> Any:
        if getattr(self, "_strelton_skip_auto", False):
            return original(self, environ, start_response)
        middleware = getattr(self, "_strelton_auto_middleware", None)
        if middleware is None:
            install_flask(self)
            middleware = WSGIMiddleware(
                original.__get__(self, type(self)),
                handler=_HANDLER,
                framework="flask",
                tracing=_TRACING,
                auto=True,
            )
            self._strelton_auto_middleware = middleware
        return middleware(environ, start_response)

    wsgi_app._strelton_auto = True
    Flask.wsgi_app = wsgi_app


def _patch_build_stack(cls: Any, framework: str) -> None:
    from .frameworks import ASGIMiddleware

    original = cls.build_middleware_stack
    if getattr(original, "_strelton_auto", False):
        return

    def build_middleware_stack(self: Any) -> Any:
        if getattr(self, "_strelton_skip_auto", False):
            return original(self)
        return ASGIMiddleware(
            original(self),
            handler=_HANDLER,
            framework=framework,
            tracing=_TRACING,
            auto=True,
        )

    build_middleware_stack._strelton_auto = True
    cls.build_middleware_stack = build_middleware_stack


def _install_starlette() -> None:
    from starlette.applications import Starlette

    _patch_build_stack(Starlette, "starlette")


def _install_fastapi() -> None:
    import fastapi

    if not hasattr(fastapi, "FastAPI"):
        raise RuntimeError("fastapi is not ready")
    _patch_build_stack(fastapi.FastAPI, "fastapi")


def _install_celery() -> None:
    from .celery_integration import install_celery

    install_celery(handler=_HANDLER, tracing=_TRACING)


def _install_sqlalchemy() -> None:
    from .db import install_sqlalchemy

    install_sqlalchemy()


_INSTALLERS = {
    "django": _install_django,
    "flask": _install_flask,
    "fastapi": _install_fastapi,
    "starlette": _install_starlette,
    "celery": _install_celery,
    "sqlalchemy": _install_sqlalchemy,
}


__all__ = ["install_framework_auto"]
