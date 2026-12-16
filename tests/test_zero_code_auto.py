from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = ROOT / "packages"
DSN = "https://bra_test_" + "f" * 24 + "@localhost/1"


def _run(code: str) -> dict:
    env = os.environ.copy()
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        str(PACKAGES) if not existing else f"{PACKAGES}{os.pathsep}{existing}"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        timeout=90,
        env=env,
    )
    assert result.returncode == 0, result.stderr
    for line in result.stdout.splitlines():
        if line.startswith("RESULT:"):
            return json.loads(line[7:])
    raise AssertionError(result.stdout)


def _init_line() -> str:
    return (
        "import strelton\n"
        "events = []\n"
        f"strelton.init(dsn={DSN!r}, dry_run=True, handler=events.append, "
        "tracing=False, release='test', environment='test')\n"
    )


def _errors_payload() -> str:
    return (
        "print('RESULT:' + json.dumps(["
        "{'event_type': event.get('event_type'), "
        "'framework': event.get('framework'), "
        "'method': event.get('method'), "
        "'route': event.get('route'), "
        "'transaction': event.get('transaction'), "
        "'query': (event.get('request') or {}).get('query')} "
        "for event in events if event.get('event_type') == 'exception']))\n"
    )


def test_flask_zero_code():
    pytest.importorskip("flask")
    code = (
        "import json\n"
        + _init_line()
        + "from flask import Flask\n"
        "app = Flask(__name__)\n"
        "@app.route('/boom')\n"
        "def boom():\n"
        "    raise RuntimeError('boom')\n"
        "response = app.test_client().get('/boom?token=secret')\n"
        "assert response.status_code == 500\n"
        + _errors_payload()
    )
    events = _run(code)
    assert events[0]["framework"] == "flask"
    assert events[0]["route"] == "/boom"
    assert events[0]["transaction"] == "GET /boom"
    assert "secret" not in events[0]["query"]


def test_fastapi_zero_code():
    pytest.importorskip("fastapi")
    code = (
        "import json\n"
        + _init_line()
        + "from fastapi import FastAPI\n"
        "from starlette.testclient import TestClient\n"
        "app = FastAPI()\n"
        "@app.get('/boom')\n"
        "def boom():\n"
        "    raise RuntimeError('boom')\n"
        "client = TestClient(app, raise_server_exceptions=False)\n"
        "assert client.get('/boom?token=secret').status_code == 500\n"
        + _errors_payload()
    )
    events = _run(code)
    assert events[0]["framework"] == "fastapi"
    assert events[0]["route"] == "/boom"
    assert events[0]["transaction"] == "GET /boom"
    assert "secret" not in events[0]["query"]


def test_django_zero_code():
    pytest.importorskip("django")
    code = (
        "import io\n"
        "import json\n"
        + _init_line()
        + "from django.conf import settings\n"
        "settings.configure(DEBUG=False, ALLOWED_HOSTS=['*'], "
        "ROOT_URLCONF=__name__, SECRET_KEY='x', MIDDLEWARE=[])\n"
        "import django\n"
        "django.setup()\n"
        "from django.urls import path\n"
        "def boom(request):\n"
        "    raise RuntimeError('boom')\n"
        "urlpatterns = [path('boom', boom)]\n"
        "from django.core.wsgi import get_wsgi_application\n"
        "app = get_wsgi_application()\n"
        "environ = {'REQUEST_METHOD': 'GET', 'PATH_INFO': '/boom', "
        "'QUERY_STRING': 'token=secret', 'wsgi.input': io.BytesIO(b''), "
        "'wsgi.url_scheme': 'http', 'SERVER_NAME': 'test', "
        "'SERVER_PORT': '80', 'HTTP_HOST': 'test'}\n"
        "try:\n"
        "    list(app(environ, lambda status, headers, exc_info=None: None))\n"
        "except Exception:\n"
        "    pass\n"
        + _errors_payload()
    )
    events = _run(code)
    assert events[0]["framework"] == "django"
    assert events[0]["route"] == "/boom"
    assert events[0]["transaction"] == "GET /boom"


def test_celery_zero_code():
    pytest.importorskip("celery")
    code = (
        "import json\n"
        + _init_line()
        + "from celery import Celery\n"
        "app = Celery('auto', broker='memory://')\n"
        "@app.task\n"
        "def fail():\n"
        "    raise RuntimeError('celery boom')\n"
        "try:\n"
        "    fail()\n"
        "except Exception:\n"
        "    pass\n"
        + _errors_payload()
    )
    events = _run(code)
    assert events[0]["framework"] == "celery"
    assert events[0]["transaction"] == "celery auto.fail"


def test_sqlalchemy_zero_code():
    pytest.importorskip("sqlalchemy")
    code = (
        "import json\n"
        "import strelton\n"
        "events = []\n"
        f"strelton.init(dsn={DSN!r}, dry_run=True, handler=events.append, "
        "tracing=True, traces_sample_rate=1.0, release='test', "
        "environment='test')\n"
        "from sqlalchemy import create_engine, text\n"
        "engine = create_engine('sqlite:///:memory:')\n"
        "with engine.connect() as connection:\n"
        "    connection.execute(text('select 1'))\n"
        "print('RESULT:' + json.dumps(["
        "{'type': event.get('type'), "
        "'db_system': (event.get('attributes') or {}).get('db.system')} "
        "for event in events if event.get('type') == 'span']))\n"
    )
    events = _run(code)
    assert any(event["db_system"] == "sqlalchemy" for event in events)


def test_requests_zero_code():
    pytest.importorskip("requests")
    code = (
        "import json\n"
        "import threading\n"
        "from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer\n"
        "class Handler(BaseHTTPRequestHandler):\n"
        "    def do_GET(self):\n"
        "        self.send_response(200)\n"
        "        self.end_headers()\n"
        "        self.wfile.write(b'ok')\n"
        "    def log_message(self, *args):\n"
        "        pass\n"
        "server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)\n"
        "threading.Thread(target=server.serve_forever, daemon=True).start()\n"
        + _init_line()
        + "import requests\n"
        "requests.get(f'http://127.0.0.1:{server.server_port}/health?token=secret', "
        "timeout=2)\n"
        "server.shutdown()\n"
        "print('RESULT:' + json.dumps(["
        "{'type': event.get('type'), 'status': event.get('status')} "
        "for event in events if event.get('type') == 'http_client']))\n"
    )
    events = _run(code)
    assert events and events[0]["status"] == 200


def test_disabled_integrations_skips_framework_auto():
    pytest.importorskip("flask")
    code = (
        "import json\n"
        "import strelton\n"
        "events = []\n"
        f"strelton.init(dsn={DSN!r}, dry_run=True, handler=events.append, "
        "tracing=False, release='test', environment='test', "
        "disabled_integrations=['flask'])\n"
        "from flask import Flask\n"
        "app = Flask(__name__)\n"
        "@app.route('/boom')\n"
        "def boom():\n"
        "    raise RuntimeError('boom')\n"
        "response = app.test_client().get('/boom')\n"
        "assert response.status_code == 500\n"
        "print('RESULT:' + json.dumps([event for event in events "
        "if event.get('event_type') == 'exception']))\n"
    )
    assert _run(code) == []


def test_default_integrations_false_skips_framework_auto():
    pytest.importorskip("flask")
    code = (
        "import json\n"
        "import strelton\n"
        "events = []\n"
        f"strelton.init(dsn={DSN!r}, dry_run=True, handler=events.append, "
        "tracing=False, release='test', environment='test', "
        "default_integrations=False)\n"
        "from flask import Flask\n"
        "app = Flask(__name__)\n"
        "@app.route('/boom')\n"
        "def boom():\n"
        "    raise RuntimeError('boom')\n"
        "response = app.test_client().get('/boom')\n"
        "assert response.status_code == 500\n"
        "print('RESULT:' + json.dumps([event for event in events "
        "if event.get('event_type') == 'exception']))\n"
    )
    assert _run(code) == []


def test_httpx_zero_code():
    pytest.importorskip("httpx")
    code = (
        "import json\n"
        "import threading\n"
        "from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer\n"
        "class Handler(BaseHTTPRequestHandler):\n"
        "    def do_GET(self):\n"
        "        self.send_response(200)\n"
        "        self.end_headers()\n"
        "        self.wfile.write(b'ok')\n"
        "    def log_message(self, *args):\n"
        "        pass\n"
        "server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)\n"
        "threading.Thread(target=server.serve_forever, daemon=True).start()\n"
        + _init_line()
        + "import httpx\n"
        "httpx.get(f'http://127.0.0.1:{server.server_port}/health?token=secret', "
        "timeout=2)\n"
        "server.shutdown()\n"
        "print('RESULT:' + json.dumps(["
        "{'type': event.get('type'), 'status': event.get('status')} "
        "for event in events if event.get('type') == 'http_client']))\n"
    )
    events = _run(code)
    assert events and events[0]["status"] == 200


def test_init_after_django_import_does_not_deadlock():
    pytest.importorskip("django")
    code = (
        "import json\n"
        "import django\n"
        + _init_line()
        + "print('RESULT:' + json.dumps({'ok': True}))\n"
    )
    assert _run(code) == {"ok": True}


def test_init_framework_applies_zero_config(tmp_path):
    pytest.importorskip("flask")
    app = tmp_path / "app.py"
    app.write_text(
        "from flask import Flask\napp = Flask(__name__)\n",
        encoding="utf-8",
    )
    env = os.environ.copy()
    env["PYTHONPATH"] = str(PACKAGES)
    env["STRELTON_CONFIG_DIR"] = str(tmp_path / "config")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "strelton",
            "--json",
            "init",
            "--dsn",
            DSN,
            "--framework",
            "flask",
            "--root",
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        timeout=60,
        env=env,
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["framework"] == "flask"
    assert payload["applied"] == ["app.py"]
    assert payload["verify"]["ok"] is True
    updated = app.read_text(encoding="utf-8")
    assert "# strelton:wizard" in updated
    assert "strelton.init()" in updated


def test_framework_auto_emits_trace():
    pytest.importorskip("flask")
    code = (
        "import json\n"
        "import strelton\n"
        "events = []\n"
        f"strelton.init(dsn={DSN!r}, dry_run=True, handler=events.append, "
        "tracing=True, traces_sample_rate=1.0, release='test', "
        "environment='test')\n"
        "from flask import Flask\n"
        "app = Flask(__name__)\n"
        "@app.route('/ok')\n"
        "def ok():\n"
        "    return 'ok'\n"
        "assert app.test_client().get('/ok').status_code == 200\n"
        "print('RESULT:' + json.dumps(["
        "{'type': event.get('type'), 'name': event.get('name')} "
        "for event in events if event.get('type') == 'span']))\n"
    )
    events = _run(code)
    assert any(event["name"] == "GET /ok" for event in events)
