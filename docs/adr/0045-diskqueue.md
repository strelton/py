# ADR-0045 — Crash-Safe Disk Queue

Status: accepted
Date: 2026-12-13

## Context

Workbook P-060 requires a durable queue so accepted events survive a process crash.

## Decision

- `DiskQueue` stores each event as one JSON file under a spool directory.
- Writes go to a temporary file, are fsynced when enabled, then atomically renamed into place. Directory metadata is fsynced after the rename.
- `recover` removes leftover temporary files from interrupted writes.
- `peek` returns events in filename order; `ack` unlinks one item; `purge` removes all items.
- Capacity is bounded by event count and total bytes.
- Optional encryption is a pair of caller-supplied encrypt and decrypt callables. The SDK does not ship a cipher.

## Consequences and limits

- One file per event costs inode space; this favours correctness over very high throughput.
- Acknowledged items are deleted, not archived.
- Encryption is only as strong as the caller's cipher and key management.
- The queue is local to one host and does not coordinate multiple consumers.
