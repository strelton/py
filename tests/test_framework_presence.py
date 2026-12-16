from __future__ import annotations

import importlib.util
import os

import pytest

FRAMEWORKS = {
    "django": "django",
    "flask": "flask",
    "fastapi": "fastapi",
    "starlette": "starlette",
    "litestar": "litestar",
    "falcon": "falcon",
    "pyramid": "pyramid",
    "quart": "quart",
    "bottle": "bottle",
    "cherrypy": "cherrypy",
    "hug": "hug",
    "blacksheep": "blacksheep",
    "robyn": "robyn",
    "reflex": "reflex",
    "aiohttp": "aiohttp",
    "sanic": "sanic",
    "tornado": "tornado",
}


@pytest.mark.parametrize("framework,module", sorted(FRAMEWORKS.items()))
def test_required_framework_is_installed(framework, module):
    if os.environ.get("STRELTON_REQUIRE_FRAMEWORKS") != "1":
        pytest.skip("set STRELTON_REQUIRE_FRAMEWORKS=1 to enforce the full matrix")
    assert importlib.util.find_spec(module) is not None, f"{framework} is not installed"
