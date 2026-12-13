# Baseline — Wizard v1 (P-039)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit wizard
PASS wizard
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit wizard-real
PASS wizard-real
```

Real scaffold output:

```
{"celery": true, "django": true, "fastapi": true, "flask": true, "lambda": true}
```

The real-scaffold drill completes in about 1.3 seconds, well under the 90-second first-event target.

## Covered

- Detection of Django, Flask, FastAPI and Celery from requirements.
- Unknown framework rejection.
- Framework-specific recipes:
  - Django wraps `application` with `wsgi_middleware`.
  - Flask wraps `app.wsgi_app` with `wsgi_middleware`.
  - FastAPI wraps `app` with `asgi_middleware`.
  - Celery registers a `task_failure` signal.
  - Lambda decorates `lambda_handler` with `_strelton_lambda_handler`.
- Recipes pass `handler=strelton.capture_event`, so request events reach the SDK.
- Targets that do not define the recipe symbol fall back to a safe bootstrap file.
- Plan preview, apply, content verification and undo for all five frameworks.
- Undo from the saved manifest restores an existing file.
- A target changed after planning is rejected.
- CLI detect, plan, apply and undo return JSON.
- Real Django, Flask, FastAPI, Celery and Lambda scaffolds each produce a delivered event.

## Not proven

- Dependency files and deployment manifests are not edited.
- Django ASGI, Celery workers with a real broker and AWS Lambda runtime freeze/thaw are outside this drill.
