from __future__ import annotations

import importlib.abc
import sys
import threading
from collections.abc import Callable
from typing import Any

_lock = threading.Lock()
_callbacks: list[Callable[[str], None]] = []
_finder: "_CallbackFinder | None" = None
_local = threading.local()


def _notify(name: str) -> None:
    if getattr(_local, "running", False):
        return
    _local.running = True
    try:
        with _lock:
            callbacks = tuple(_callbacks)
        for callback in callbacks:
            try:
                callback(name)
            except Exception:
                continue
    finally:
        _local.running = False


class _CallbackLoader(importlib.abc.Loader):
    def __init__(self, loader: importlib.abc.Loader) -> None:
        self.loader = loader

    def create_module(self, spec: Any) -> Any:
        create = getattr(self.loader, "create_module", None)
        return create(spec) if create is not None else None

    def exec_module(self, module: Any) -> None:
        exec_module = getattr(self.loader, "exec_module", None)
        if exec_module is not None:
            exec_module(module)
        else:
            loaded = self.loader.load_module(module.__name__)
            if loaded is not module:
                module.__dict__.update(loaded.__dict__)
        _notify(module.__name__)

    def load_module(self, fullname: str) -> Any:
        module = self.loader.load_module(fullname)
        _notify(fullname)
        return module

    def __getattr__(self, name: str) -> Any:
        return getattr(self.loader, name)


class _CallbackFinder(importlib.abc.MetaPathFinder):
    def find_spec(
        self,
        fullname: str,
        path: Any = None,
        target: Any = None,
    ) -> Any:
        for finder in tuple(sys.meta_path):
            if finder is self:
                continue
            find_spec = getattr(finder, "find_spec", None)
            if find_spec is None:
                continue
            spec = find_spec(fullname, path, target)
            if spec is None:
                continue
            if spec.loader is not None and not isinstance(spec.loader, _CallbackLoader):
                spec.loader = _CallbackLoader(spec.loader)
            return spec
        return None


def register_import_callback(callback: Callable[[str], None]) -> None:
    """Run callback after a module finishes importing.

    A meta path finder replaces the old global builtins.__import__ wrapper.
    Cached import statements keep the interpreter's fast path and are not
    routed through Python code.
    """
    global _finder
    with _lock:
        if callback not in _callbacks:
            _callbacks.append(callback)
        if _finder is not None:
            return
        _finder = _CallbackFinder()
        sys.meta_path.insert(0, _finder)


__all__ = ["register_import_callback"]
