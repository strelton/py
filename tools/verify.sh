#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
python3 tools/conformance.py
uv run --with ruff ruff check .
uv run --with mypy mypy packages/strelton/src
