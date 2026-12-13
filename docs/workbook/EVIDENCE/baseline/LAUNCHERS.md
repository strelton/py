# Baseline — Launcher drills (P-033)

Run 2026-12-13 on CPython 3.12.16 with gunicorn 27.0.1, uvicorn 0.56.0,
uWSGI 2.0.31, hypercorn and daphne 4.2.3.

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit launchers
PASS launchers (4445.5 ms)
```

```
{"daphne_facts": true, "env_detection": true, "gunicorn_facts": true,
 "hypercorn_facts": true, "real_daphne": true, "real_gunicorn": true,
 "real_hypercorn": true, "real_uvicorn": true,
 "real_uwsgi_no_threads": true, "real_uwsgi_threads": true,
 "uvicorn_facts": true, "uwsgi_available": true, "uwsgi_facts": true,
 "uwsgi_no_threads": true}
```

## Covered

- Parsing workers, threads, worker class, preload, max-requests and timeouts
  for gunicorn, uvicorn, uWSGI, hypercorn and daphne.
- Real servers start, answer a request and deliver an SDK event.
- uWSGI without threads uses inline delivery; uWSGI with two threads uses the
  thread transport.
- Environment detection through `GUNICORN_CMD_ARGS` and `UWSGI_ORIGINAL_CMD`.

## Limits

- uWSGI 2.0.31 crashes with CPython 3.13 threads here, so the launcher drill is
  pinned to CPython 3.12. This is an environment limitation.
