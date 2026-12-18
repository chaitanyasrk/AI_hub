#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
project_dir=$PWD
export MLFLOW_DISABLE_TELEMETRY=true MLFLOW_DISABLE_AGENT_HINT=1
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
cli="$smoke_dir/venv/bin/cycle-evidence"
"$cli" trace --example reused-invoice > "$project_dir/reports/shared-invoice.json"
"$cli" bench --track-db "$smoke_dir/evaluation.sqlite" > "$project_dir/reports/benchmark.json"
"$smoke_dir/venv/bin/python" - "$project_dir/reports" "$smoke_dir/evaluation.sqlite" <<'PY'
import json
import sys
from pathlib import Path
from mlflow.tracking import MlflowClient

reports = Path(sys.argv[1])
memo = json.loads((reports / "shared-invoice.json").read_bytes())
if memo["status"] != "needs_review" or memo["shared_references"][0]["invoice"] != "INV-106":
    raise SystemExit("The installed wheel missed a shared invoice")
results = json.loads((reports / "benchmark.json").read_bytes())
run = MlflowClient(tracking_uri="sqlite:///" + sys.argv[2]).get_run(results["mlflow_run_id"])
if run.info.status != "FINISHED" or run.data.metrics["linked.citation_hits"] != 33:
    raise SystemExit("The installed wheel failed to record the benchmark")
PY
mkdir -p "$project_dir/dist"
cp "$smoke_dir"/dist/*.whl "$project_dir/dist/"
