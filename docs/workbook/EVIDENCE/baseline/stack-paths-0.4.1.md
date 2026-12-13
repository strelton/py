# Stack path evidence for 0.4.1

Date: 2026-12-13

## Change

`core/stack.py` now emits both `filename` and `abs_path` for every frame.
In-app frames keep a path relative to the configured root, including parent
directories. Frames outside the application keep the absolute path instead of
collapsing to `os.path.basename(...)`.

## Drill

`tools/drills/stack_drill.py` checks:

- in-app filenames contain a directory separator and stay relative;
- every frame has an absolute `abs_path`;
- frames from a `json.loads` failure outside the application keep absolute
  paths and parent directories;
- frames whose module starts with `strelton.` are not marked in-app after the
  domain package move.

Result: `stack-capture` passes.

## Version

`packages/strelton/pyproject.toml`, `strelton.__version__` and the transport
`User-Agent` report `0.4.1`. The facade drill reads the version dynamically.
