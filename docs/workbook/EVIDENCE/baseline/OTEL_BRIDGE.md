# Baseline — OpenTelemetry Bridge (P-065)

Run 2026-12-13 on CPython 3.13.15.

```
$ PYTHONPATH=packages/strelton/src:tools python3 -m drillkit otel-bridge
PASS otel-bridge (45.7 ms)
```

```
{"bridge": true, "convert": true, "internal": true, "invalid": true,
 "many": true, "no_parent": true, "object": true, "otel_sdk": true,
 "otel_sdk_span": true}
```

Covers identifier normalisation, nanosecond timestamps, span kind and status mapping, links, resources, exporter calls, failure counts, object conversion and invalid input. The real OpenTelemetry SDK records an exported span with the expected name, attributes and error status; the API is imported lazily so it stays optional.
