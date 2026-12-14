#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
project_dir=$PWD
mkdir -p reports
uv sync --locked
uv run --locked ruff check src tests scripts/ragas_reference.py
uv run --locked ruff format --check src tests scripts/ragas_reference.py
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
"$smoke_dir/venv/bin/clausepath" bench > "$project_dir/reports/benchmark.json"
"$smoke_dir/venv/bin/clausepath" search 'statement reprint by courier' > "$project_dir/reports/example.json"
"$smoke_dir/venv/bin/python" - "$project_dir/reports" <<'PY'
import json
import sys
from pathlib import Path

reports = Path(sys.argv[1])
comparison = json.loads((reports / "benchmark.json").read_bytes())["modes"]
counts = {mode: row["exact_answerable"] for mode, row in comparison.items()}
if counts != {"flat": 3, "all-links": 3, "matched-links": 11}:
    raise SystemExit(f"Installed wheel produced unexpected evidence sets: {counts}")
example = json.loads((reports / "example.json").read_bytes())
if [card["id"] for card in example["evidence"]] != ["STMT", "ANN-B"]:
    raise SystemExit("Installed wheel did not retrieve the dispatch annex")
PY
mkdir -p "$project_dir/dist"
cp "$smoke_dir"/dist/*.whl "$project_dir/dist/"
