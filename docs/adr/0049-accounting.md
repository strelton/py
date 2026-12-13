# ADR-0049 — Per-Request CPU and Allocation Accounting

Status: accepted
Date: 2026-12-13

## Context

Workbook P-061 and PCAP-T22 require per-request CPU and allocation accounting.

## Decision

- `RequestAccounting` records process CPU time and wall time between start and stop.
- Allocation accounting is opt-in. When enabled, the tracker starts `tracemalloc` if it is not already tracing, records the baseline, resets the peak and reports allocated and peak bytes for the request.
- `accounting` is a context manager that stops the tracker even when the body raises.
- Starting twice and stopping before start raise `AccountingError`.

## Consequences and limits

- CPU time is process-wide, not thread-local.
- Allocation bytes are only available when `tracemalloc` is enabled.
- If another component already traces allocations, resetting the peak affects that global tracing session.
- The tracker does not emit spans or metrics by itself.
