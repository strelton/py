#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
python3 tools/secret_scan.py packages tests tools README.md CLAIMS.md
python3 tools/items_audit.py
python3 tools/conformance.py
PYTHONPATH=packages:tools python3 tools/edge_catalog.py --check
uv run --with ruff ruff check .
uv run --with mypy mypy packages/strelton
PYTHONPATH=packages:. uv run --with pytest --with requests --with httpx --with flask --with bottle --with fastapi pytest -q
