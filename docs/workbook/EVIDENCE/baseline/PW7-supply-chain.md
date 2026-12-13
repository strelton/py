# PW7 supply-chain evidence

Date: 2026-12-13

`ops/supply_chain.py` adds `DistributionInfo`, `SupplyChainFinding`,
`SupplyChainReport`, `audit_distributions`, `scan_installed` and
`supply_chain_event`.

`audit_distributions` normalises names by lowercasing and replacing
underscores and dots with hyphens. It reports missing names or versions,
duplicate normalised names, names within one edit or adjacent transposition of
a trusted name, and top-level site-packages entries not owned by an installed
distribution. Findings are capped by `max_findings` and the report records
truncation.

`scan_installed` reads distribution names, versions and `top_level.txt` from
`importlib.metadata`, plus optional directory entry names. It does not read
package files or execute installed code.

The `supply-chain` drill checks normalisation, duplicate names, typosquat
transposition, missing metadata, unowned entries, truncation, event shape and an
installed scan. It passes.

Version: `strelton.__version__`, `packages/strelton/pyproject.toml`, `uv.lock`
and the hello drill report `0.4.9`.
