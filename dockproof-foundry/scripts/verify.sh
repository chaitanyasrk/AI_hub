#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
project_dir=$PWD
mkdir -p reports
uv sync --locked
uv run --locked ruff check src tests
uv run --locked ruff format --check src tests
uv run --locked pytest -q --junitxml=reports/tests.xml --cov-report=xml:reports/coverage.xml
uv run --locked bandit -r src -f json -o reports/bandit.json
uv audit --locked --output-format json > reports/dependencies.json

smoke_dir=$(mktemp -d)
trap 'rm -rf "$smoke_dir"' EXIT
uv build --no-build-isolation --wheel --out-dir "$smoke_dir/dist"
uv run --locked twine check --strict "$smoke_dir"/dist/*.whl
uv export --locked --no-dev --no-emit-project --format requirements.txt -o "$smoke_dir/runtime.txt" >/dev/null
uv venv "$smoke_dir/venv" --python "$(uv run --locked python -c 'import sys; print(sys.executable)')"
uv pip install --python "$smoke_dir/venv/bin/python" --require-hashes -r "$smoke_dir/runtime.txt"
uv pip install --python "$smoke_dir/venv/bin/python" --no-deps "$smoke_dir"/dist/*.whl
cd "$smoke_dir"
cli="$smoke_dir/venv/bin/dockproof"
"$cli" check --example two-skus > "$project_dir/reports/receipt.json"
"$cli" bench > "$project_dir/reports/benchmark.json"
"$smoke_dir/venv/bin/python" - "$project_dir/reports" <<'PY'
import json
import sys
from pathlib import Path

reports = Path(sys.argv[1])
receipt = json.loads((reports / "receipt.json").read_bytes())
if [(r["sku"], r["received_each"]) for r in receipt["items"]] != [("BRG-8", 24), ("PIN-3", 9)]:
    raise SystemExit("Installed wheel failed the receiving example")
bench = json.loads((reports / "benchmark.json").read_bytes())
if (bench["extraction"]["exact"], bench["rules"]["exact"], bench["mutations"]["sent_to_review"]) != (5, 8, 7):
    raise SystemExit("Installed wheel failed the replay benchmark")
PY
mkdir -p "$project_dir/dist"
cp "$smoke_dir"/dist/*.whl "$project_dir/dist/"
