# Baseline — Transport (P-018)

Run 2026-12-13 on CPython 3.13.15.

## Drill

```
$ PYTHONPATH=tools python3 -m drillkit transport
PASS transport (1112.3 ms)
```

Direct probe output:

```
{"at_exit": true, "breaker": true, "failed": true, "inline": true,
 "retry": true, "sent": true, "threaded": true}
```

## Covered

- Inline delivery reaches the simulator.
- Thread mode delivers three events and flushes.
- At-exit mode buffers, flushes and delivers.
- Sent counters match.
- A failing endpoint retries once per send.
- Two failing sends open the breaker; the third send makes no request.
- The breaker records the expected request count.

## Limits

- Drops under full queue are counted, not exercised deterministically here.
- At-exit delivery can be lost on hard kills.
- No disk persistence yet (P-060).
