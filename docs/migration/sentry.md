# Migrating from Sentry

Strelton does not ship a Sentry runtime shim or claim drop-in compatibility. The supported path is a clearly labelled, one-way source importer:

```bash
strelton migrate from-sentry --root .
```

The preview lists every `sentry_sdk` reference and prints a unified diff. Nothing is written.

Apply the rewrite with:

```bash
strelton migrate from-sentry --root . --apply
```

Each changed file gets a `.strelton.bak` backup. The importer rewrites:

- `import sentry_sdk` to `import strelton`
- `import sentry_sdk as sentry` to `import strelton as sentry`
- `from sentry_sdk import init, capture_exception` to `from strelton import ...`
- `sentry_sdk.<name>` to `strelton.<name>`

The command exits non-zero and refuses to write a file when it finds surfaces with no Strelton equivalent:

- `sentry_sdk.integrations`
- `sentry_sdk.profiler`
- `sentry_sdk.metrics`
- `sentry_sdk.crons`
- `sentry_sdk.consts`

Review those call sites manually. For a staged rollout, keep the existing Sentry SDK active and send a second copy of telemetry through the [OpenTelemetry bridge](opentelemetry.md). That is a labelled dual-send migration, not a compatibility claim.
