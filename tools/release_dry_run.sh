#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
rm -rf dist
uv build packages/strelton --out-dir dist --clear
for wheel in dist/*.whl; do
  python3 tools/wheel_audit.py "$wheel"
done
