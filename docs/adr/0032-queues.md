# ADR-0032 — Queue Spans and Trace Continuation

Status: accepted
Date: 2026-12-13

## Context

Workbook P-049 and PCAP-D05/T12 require task-queue spans and trace continuation across producers and workers for RQ, Dramatiq, Huey, ARQ, Kafka and RabbitMQ clients.

## Decision

- `strelton.queues.publish_span` starts a `queue.publish` span and produces a `QueueEnvelope` with a message identifier and propagation headers.
- `consume_span` starts a `queue.consume` transaction using `continue_trace` from the supplied headers. The consumer trace id matches the producer and the consumer parent span id is the producer span id.
- Propagation uses the existing W3C `traceparent`, `tracestate` and `baggage` helpers. `inject_headers` returns the current span headers and `extract_headers` returns a `TraceContext`.
- `attempt` is recorded as `messaging.attempt` so retries remain visible on consumer spans.
- `instrument_rq` adds the propagation headers to RQ job metadata.
- `instrument_dramatiq` adds the headers to Dramatiq message options.
- `instrument_kafka_producer` appends propagation headers to Kafka header lists and preserves existing headers.
- `instrument_pika` adds propagation headers to RabbitMQ properties, creating properties when absent.
- `instrument_aio_pika` adds propagation headers to aio-pika message headers.
- `instrument_huey` and `instrument_arq` emit publish spans. Their standard enqueue APIs do not provide a header channel, so trace continuation depends on the caller carrying headers or using `consume_span` directly.
- Producer and consumer spans finish `ok` or `error` and are delivered through the tracing pipeline.

## Consequences and limits

- Trace continuation is only automatic where the client exposes headers or metadata.
- Huey and ARQ need an application-level header carrier for continuation; the SDK does not change task signatures.
- The adapters are proxies. Code that holds the original client object bypasses the instrumentation.
- Queue spans require tracing to be enabled.
- Retry and dead-letter counts are recorded by the application through the `attempt` attribute and job check-ins; the SDK does not inspect broker internals.
