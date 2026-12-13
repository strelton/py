# PW6 package layout evidence

Date: 2026-12-13

## Layout

```
packages/strelton/src/strelton/
├── __init__.py
├── __main__.py
├── _facade.py
├── cli.py
├── _compat/          compatibility re-exports for old top-level paths
├── _remote/          signed remote configuration keys
├── core/             config, connection, consent, redaction, scopes, stack, hooks
├── observability/    tracing, logs, metrics, transport, capture, health, SLO
├── runtime/          process, reloader, crash files, pools, launchers, jobs
├── integrations/     web, frameworks, databases, queues, orchestration, MCP
├── ai/               provider, agent and budget instrumentation
└── ops/              doctor, inventory, explain, advisors, verification, wizard
```

`strelton._compat` is added to the package `__path__`, so imports such as
`strelton.tracing`, `strelton.metrics` and `strelton.run` still resolve.

## Gate

`bash tools/verify.sh`

```
conformance: 268 files, 0 problems
All checks passed!
Success: no issues found in 170 source files
```

## Drills

`PYTHONPATH=packages/strelton/src:tools python3 -m drillkit all`

Result: `88 passed, 0 failed`, exit `0`.

The `facade` drill checks that `strelton.transport` is loaded lazily after
`strelton.Transport` is accessed. The `jobs` drill checks `python -m strelton.run`.
Both pass with the compatibility path.

## Import checks

- `import strelton.tracing` and `import strelton._compat.tracing` both work.
- `python -m strelton.run --help` exits zero.
- `mypy` checks 170 files: implementations, domain package inits and shims.
