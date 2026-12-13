# ADR-0052 — Host Agent Link

Status: accepted
Date: 2026-12-13

## Context

Workbook P-059 and section 4.6 require a host agent link with transport, identity, a correlation block and deploy ids.

## Decision

- `HostIdentity` carries host id, process id, boot id, deploy id, service and environment.
- `new_identity` reads the hostname, process id and Linux boot id, and takes deploy, service and environment from `STRELTON_DEPLOY_ID`, `STRELTON_SERVICE` and `STRELTON_ENVIRONMENT`.
- `CorrelationBlock` carries trace, span, request, session and user-hash values. Trace and span ids are validated and lowercased.
- `HostAgentLink` wraps an event in an envelope with the identity, deploy id and correlation block, queues it and sends through a caller-supplied sender.
- Queue capacity is bounded; failed sends stay queued and are counted.

## Consequences and limits

- Transport is an in-memory queue plus a sender callback. It does not open a socket or authenticate to a host agent.
- Durable spooling is available separately through `DiskQueue`.
- Deploy ids fall back to hostname plus boot id when the environment does not provide one.
- There is no retry backoff or acknowledgement protocol yet.
