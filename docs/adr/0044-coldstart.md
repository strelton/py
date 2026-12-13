# ADR-0044 — Cold Start and Import Time Analysis

Status: accepted
Date: 2026-12-13

## Context

Workbook P-069 and PCAP-H14/T24 require cold-start phase measurement and import-time analysis.

## Decision

- `ColdStartTracker` records allowlisted phases with a monotonic clock: process start, SDK init, app init, first event and first request.
- Marks must move forward. The summary reports total milliseconds, per-phase duration and the first-event duration.
- `analyze_importtime` parses `python -X importtime` lines, totals self time and returns the slowest modules by self and cumulative time.
- `cold_start_report` combines a tracker or import-time text with a millisecond budget.
- The CLI exposes `strelton coldstart --importtime <file>`.

## Consequences and limits

- The SDK does not launch an interpreter or capture importtime automatically. Callers run `python -X importtime` and pass the output.
- The parser expects the standard CPython line format; other formats are ignored.
- The tracker records phases but does not integrate with `strelton.init` or the serverless wrapper yet.
