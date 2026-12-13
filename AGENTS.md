# AGENTS.md

The permanent rules for this repository are in [agent.md](agent.md). Read it first; it overrides this file wherever they conflict.

Development secrets are managed with `tools/secret_manager.py` and stored in the git-ignored `.secrets/` directory. Never commit credentials.

Work is tracked in `docs/workbook/PROGRESS.md`. Assurance comes from practical drills, not code-based tests.

## Commands

Gate: `bash tools/verify.sh` (conformance, ruff, mypy).

Drill: `PYTHONPATH=packages/strelton/src:tools python3 -m drillkit <name>`.

Redaction is always-on in `_facade._deliver`; configure it with `STRELTON_REDACTION_*` and verify it with the `redaction` drill.

Git does not consume `GITHUB_TOKEN` by itself. Push with an inline credential helper:

```sh
python3 tools/secret_manager.py run -- bash -c 'git -c credential.helper="!f() { echo username=x-access-token; echo password=$GITHUB_TOKEN; }; f" push origin <branch>'
```
