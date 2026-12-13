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
"$smoke_dir/venv/bin/shiftlex" --note 'finch looks faint' > "$project_dir/reports/evaluation.json"
cd "$project_dir"
dbcli=$(bash scripts/cli-tool.sh "$smoke_dir/cli")
"$dbcli" bundle schema > "$smoke_dir/schema.json"
uv run --locked python - "$smoke_dir" <<'PY'
import json
import sys
from pathlib import Path

import jsonschema_rs
import yaml

scratch = Path(sys.argv[1])
bundle = yaml.safe_load(Path("databricks.yml").read_text())
jsonschema_rs.validate(json.loads((scratch / "schema.json").read_bytes()), bundle)
job = bundle["resources"]["jobs"]["evaluate_routes"]
wheel = job["environments"][0]["spec"]["dependencies"][0]
if not (scratch / wheel).is_file():
    raise SystemExit("Bundle references a wheel that was not built")
result = json.loads(Path("reports/evaluation.json").read_bytes())
if (result["selected"], result["queue"]) != ("candidate", "label"):
    raise SystemExit("Installed wheel failed the routing smoke test")
PY
mkdir -p dist
cp "$smoke_dir"/dist/*.whl dist/
