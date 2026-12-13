# Baseline — Queues (P-049)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit queues
PASS queues (713.7 ms)
```

Probe output:

```
{"aio_pika": true, "aio_pika_headers": true, "arq": true,
 "consume_error": true, "consume_span": true, "continuation": true,
 "dramatiq": true, "dramatiq_headers": true, "headers": true,
 "huey": true, "init": true, "kafka": true, "kafka_headers": true,
 "pika": true, "pika_headers": true, "publish_span": true,
 "rq": true, "rq_headers": true}
```

Gate:

```
$ bash tools/verify.sh
conformance: 79 files, 0 problems
All checks passed!
Success: no issues found in 36 source files
```

## Covered

- Publish and consume spans with matching trace id and producer parent span.
- W3C propagation headers and `inject_headers`/`extract_headers`.
- Consumer attempt attribute and error status.
- RQ metadata header injection.
- Dramatiq message-option header injection.
- Huey publish span.
- ARQ async enqueue span.
- Kafka header merging with existing headers.
- Pika properties header injection.
- aio-pika message header injection.

## Limits

- Huey and ARQ standard APIs do not carry headers automatically.
- The adapters are proxies; original client references bypass them.
- Tracing must be enabled.
