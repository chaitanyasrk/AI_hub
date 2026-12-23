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
cli="$smoke_dir/venv/bin/visitbind"
"$cli" bench > "$project_dir/reports/benchmark.json"
"$cli" case correct > "$project_dir/reports/correct.json"
result=0
"$cli" case swapped-times > "$project_dir/reports/swapped.json" || result=$?
test "$result" = 1
"$smoke_dir/venv/bin/python" -I - "$project_dir/reports" <<'PY'
import json
import sys
from pathlib import Path

reports = Path(sys.argv[1])
correct = json.loads((reports / "correct.json").read_bytes())
swapped = json.loads((reports / "swapped.json").read_bytes())
benchmark = json.loads((reports / "benchmark.json").read_bytes())
if correct["handoff"].splitlines() != ["A booked 10:00 [R1]", "B booked 11:00 [B2]", "B offered 14:30 [O2]"]:
    raise SystemExit("Installed wheel produced an incorrect handoff")
if swapped["handoff"] is not None or swapped["audit"]["token_f1"] != 1 or swapped["audit"]["evidence_f1"] != 1/3:
    raise SystemExit("Installed wheel accepted or mis-scored the time swap")
if (benchmark["correct_decisions"], benchmark["wrong_drafts_with_perfect_token_f1"]) != (19, 4):
    raise SystemExit("Installed evaluator failed to reproduce the labeled comparison")
if len(benchmark["model_results"]) != 4 or any(r["handoff"] is not None for r in benchmark["model_results"].values()):
    raise SystemExit("Installed evaluator failed to reproduce the local model capture")
PY
mkdir -p "$project_dir/dist"
cp "$smoke_dir"/dist/*.whl "$project_dir/dist/"
