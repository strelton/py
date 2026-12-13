# Baseline — Release Dry Run (no publish)

Run 2026-12-13 with uv 0.13.7 on CPython 3.13.15. No upload, no tag, no release command (R-11).

## Command

```
bash tools/release_dry_run.sh
```

## Output

```
Building source distribution...
Building wheel from source distribution...
Successfully built dist/strelton-0.0.1.tar.gz
Successfully built dist/strelton-0.0.1-py3-none-any.whl
wheel: strelton-0.0.1-py3-none-any.whl
files: 5
  strelton-0.0.1.dist-info/METADATA
  strelton-0.0.1.dist-info/RECORD
  strelton-0.0.1.dist-info/WHEEL
  strelton/__init__.py
  strelton/py.typed
inspect: ok
```

## Checks

- `strelton/py.typed` present.
- No `test`, `spec` or `mock` name tokens.
- No `.pth` files.
- No secret patterns in packaged text files.
- `dist/` is git-ignored.

## Pending owner actions

Trusted publishing and PyPI name reservation cannot be done from the sandbox. See `docs/release/TRUSTED-PUBLISHING.md`.
