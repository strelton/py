# ADR-0047 — Pool Saturation Observations

Status: accepted
Date: 2026-12-13

## Context

Workbook P-068 and PCAP-D13 require database and worker pool saturation signals.

## Decision

- `PoolObserver` records bounded samples of size, checked-out connections, overflow and waiters.
- Utilization is checked-out divided by size; saturation adds waiters.
- `snapshot_from` reads common pool attributes (`size`, `checkedout` or `checked_out`, `overflow` or `_max_overflow`, `waiters`).
- `findings` reports pools at or above a saturation threshold.
- `summary` reports sample count, average utilization and maximum saturation.

## Consequences and limits

- The observer samples when the caller asks; it does not poll pools automatically.
- `attach_sqlalchemy` records checkout and checkin events when SQLAlchemy is installed; worker frameworks remain caller-driven.
- Overflow is recorded for context but does not change the saturation denominator.
