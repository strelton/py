# Comparison Baseline — Sentry Python SDK (P-008)

Run 2026-12-13 on CPython 3.13.15.

## Build from clone

```
$ git clone --depth 1 https://github.com/getsentry/sentry-python.git /tmp/sentry-python
$ cd /tmp/sentry-python && git rev-parse --short HEAD
5f9ef55
$ python3 -m pip wheel . --no-deps -w /tmp/sentry-wheel
Successfully built sentry-sdk
$ sha256sum /tmp/sentry-wheel/sentry_sdk-3.1.0-py3-none-any.whl
5ab5891694afa649a565f04d3568d381d7a44d39344c83646354594113e955e2
```

Wheel: `sentry_sdk-3.1.0-py3-none-any.whl`, 475 KiB. Installed with `pip install`.

## Measurement harness

Both packages were imported in a fresh interpreter. The harness records wall time around the import, `ru_maxrss` before and after the import, init time and 1,000 `capture_message` calls.

```
$ PYTHONPATH=packages/strelton/src python3 /tmp/bench.py sentry
{"capture_1000_ms": 283.094, "import_ms": 165.04, "init_ms": 3.559,
 "name": "sentry", "rss_after_kb": 33432, "rss_before_kb": 10368,
 "rss_delta_kb": 23064, "version": "3.1.0"}

$ PYTHONPATH=packages/strelton/src python3 /tmp/bench.py strelton
{"capture_1000_ms": 0.756, "import_ms": 2.966, "init_ms": 131.205,
 "name": "strelton", "rss_after_kb": 11136, "rss_before_kb": 10368,
 "rss_delta_kb": 768, "version": "0.0.1"}
```

## Interpretation

- Import: Sentry 165.0 ms and +23.1 MiB RSS; Strelton 3.0 ms and +0.8 MiB RSS in this harness.
- Init: Sentry 3.6 ms without a DSN and without default integrations; Strelton 131.2 ms in dry-run mode with a handler. The two init configurations are not equivalent.
- Capture: Sentry 283.1 ms for 1,000 messages without a DSN; Strelton 0.8 ms for 1,000 dry-run messages. Dry-run short-circuits delivery, so this number is a lower bound, not a transport comparison.
- The harness is a single process and a single run. It is a reproducible baseline, not a statistical benchmark.

## Reproduce

1. Build and install the wheel as above.
2. Run the harness with the `sentry` and `strelton` arguments.
3. Keep the same interpreter and machine for comparisons.
