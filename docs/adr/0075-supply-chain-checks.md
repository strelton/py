# 0075 — Supply-chain metadata checks

## Context

PW7 adds a prototype supply-chain check for installed distribution metadata:
duplicate distributions, unexpected top-level entries in site-packages and
typosquat candidates against a trusted name list. Reading package files or
executing installed code would be unsafe and expensive. The check must work on
metadata only and stay bounded.

## Decision

`strelton.ops.supply_chain` adds `DistributionInfo`, `SupplyChainFinding`,
`SupplyChainReport`, `audit_distributions`, `scan_installed` and
`supply_chain_event`.

`audit_distributions` normalises names by lowercasing and replacing
underscores and dots with hyphens. It reports missing names or versions,
duplicate normalised names, names within one edit or adjacent transposition of
a trusted name, and top-level site-packages entries not owned by an installed
distribution. The trusted list is supplied by the caller and is intended to
come from signed remote configuration. Findings are capped by `max_findings`
and the report records how many were truncated.

`scan_installed` reads distribution names, versions and `top_level.txt` from
`importlib.metadata`, plus optional directory entry names. It does not read
package files or execute installed code.

Events contain finding kinds, names, details and severity. They do not contain
file contents.

## Consequences

- The check is metadata-only and safe to run on demand.
- Typosquat detection is a heuristic and is reported as a warning, not proof.
- The trusted list must be supplied by a signed source; this module does not
  verify signatures.
- The drill covers duplicates, typosquat transposition, missing metadata,
  unowned entries, truncation and an installed scan.
