import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path
from wsgiref.util import setup_testing_defaults

from ingest.simulator import IngestServer

import strelton
from strelton.wizard import plan_wizard

KEY = "bra_test_" + "t" * 24


def main() -> int:
    checks: dict[str, bool] = {}
    server = IngestServer().start()
    try:
        checks["django"] = _django(server)
        checks["flask"] = _flask(server)
        checks["fastapi"] = _fastapi(server)
        checks["celery"] = _celery(server)
        checks["lambda"] = _lambda(server)
    finally:
        strelton.close()
        server.stop()
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _django(server: IngestServer) -> bool:
    files = {
        "settings.py": (
            "SECRET_KEY='x'\nDEBUG=True\n"
            "ROOT_URLCONF='urls'\nALLOWED_HOSTS=['*']\n"
        ),
        "urls.py": (
            "from django.http import HttpResponse\n"
            "from django.urls import path\n"
            "urlpatterns=[path('', lambda request: HttpResponse('ok'))]\n"
        ),
        "wsgi.py": (
            "import os\n"
            "from django.core.wsgi import get_wsgi_application\n"
            "os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'settings')\n"
            "application = get_wsgi_application()\n"
        ),
    }

    def invoke(module):
        environ: dict[str, object] = {}
        setup_testing_defaults(environ)
        environ["REQUEST_METHOD"] = "GET"
        environ["PATH_INFO"] = "/"
        captured: list[str] = []

        def start_response(status, headers, exc_info=None):
            captured.append(status)
            return None

        body = b"".join(module.application(environ, start_response))
        return captured[:1] == ["200 OK"] and body == b"ok"

    return _scenario(server, "django", files, "wsgi.py", invoke, "request", "django")


def _flask(server: IngestServer) -> bool:
    files = {
        "app.py": (
            "from flask import Flask\n\n"
            "app = Flask(__name__)\n\n"
            "@app.get('/')\n"
            "def index():\n"
            "    return 'ok'\n"
        )
    }

    def invoke(module):
        return module.app.test_client().get("/").status_code == 200

    return _scenario(server, "flask", files, "app.py", invoke, "request", "flask")


def _fastapi(server: IngestServer) -> bool:
    files = {
        "main.py": (
            "from fastapi import FastAPI\n\n"
            "app = FastAPI()\n\n"
            "@app.get('/')\n"
            "def index():\n"
            "    return {'ok': True}\n"
        )
    }

    def invoke(module):
        from fastapi.testclient import TestClient

        return TestClient(module.app).get("/").status_code == 200

    return _scenario(
        server,
        "fastapi",
        files,
        "main.py",
        invoke,
        "request",
        "fastapi",
    )


def _celery(server: IngestServer) -> bool:
    files = {
        "celery.py": (
            "from celery import Celery\n\n"
            "app = Celery('wizard', broker='memory://')\n"
        )
    }

    def invoke(_module):
        from celery.signals import task_failure

        task_failure.send(sender=None, exception=ValueError("boom"))
        return True

    return _scenario(server, "celery", files, "celery.py", invoke, "ValueError", "")


def _lambda(server: IngestServer) -> bool:
    files = {
        "lambda_function.py": (
            "def lambda_handler(event, context):\n"
            "    return {'ok': True}\n"
        )
    }

    def invoke(module):
        return module.lambda_handler({}, None) == {"ok": True}

    return _scenario(
        server,
        "lambda",
        files,
        "lambda_function.py",
        invoke,
        "lambda_cold_start",
        "",
    )


def _scenario(
    server: IngestServer,
    name: str,
    files: dict[str, str],
    target: str,
    invoke,
    expected_type: str,
    expected_framework: str,
) -> bool:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        for filename, text in files.items():
            (root / filename).write_text(text, encoding="utf-8")
        plan = plan_wizard(name, str(root))
        plan.apply()
        os.environ["STRELTON_DSN"] = f"http://{KEY}@127.0.0.1:{server.port}/demo"
        if name == "django":
            sys.path.insert(0, str(root))
        try:
            spec = importlib.util.spec_from_file_location(
                f"wizard_{name}_{id(root)}",
                root / target,
            )
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            start = len(server.requests())
            invoked = bool(invoke(module))
            strelton.flush(5.0)
            payloads = [
                request.get("payload", {})
                for request in server.requests()[start:]
            ]
            matched = any(
                payload.get("type") == expected_type
                and (
                    not expected_framework
                    or payload.get("framework") == expected_framework
                )
                for payload in payloads
            )
            return invoked and matched
        finally:
            if name == "django":
                sys.path.remove(str(root))
            plan.undo()
            strelton.close()


if __name__ == "__main__":
    raise SystemExit(main())
