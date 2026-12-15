#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
project_dir=$PWD
mkdir -p reports
uv sync --locked
uv run --locked ruff check src tests scripts
uv run --locked ruff format --check src tests scripts
uv run --locked pytest -q --junitxml=reports/tests.xml --cov-report=xml:reports/coverage.xml
uv run --locked bandit -r src scripts -f json -o reports/bandit.json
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
"$smoke_dir/venv/bin/roommatch" bench > "$project_dir/reports/replay.json"
"$smoke_dir/venv/bin/roommatch" match --backend replay --site Willow --room 102 \
  'The faucet keeps dripping after both taps are turned off.' > "$project_dir/reports/sample.json"
"$smoke_dir/venv/bin/python" - "$project_dir/reports" <<'PY'
import json
import sys
from pathlib import Path

reports = Path(sys.argv[1])
bench = json.loads((reports / "replay.json").read_bytes())
result = json.loads((reports / "sample.json").read_bytes())
if bench["modes"]["semantic_room"]["correct_suggestions"] != 8:
    raise SystemExit("The installed wheel could not reproduce the benchmark")
if result["ticket"] != "F-103" or result["status"] != "suggest":
    raise SystemExit("The installed wheel could not match the report in Willow room 102")
PY
mkdir -p "$project_dir/dist"
cp "$smoke_dir"/dist/*.whl "$project_dir/dist/"
