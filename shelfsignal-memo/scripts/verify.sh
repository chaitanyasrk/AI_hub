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
cli="$smoke_dir/venv/bin/shelfsignal"
"$cli" recall MINT OAK STAR > "$project_dir/reports/pickup.json"
"$cli" recall BLUE PINE MOON > "$project_dir/reports/released.json"
"$cli" bench > "$project_dir/reports/benchmark.json"
"$smoke_dir/venv/bin/python" - "$project_dir/reports" <<'PY'
import json
import sys
from pathlib import Path

reports = Path(sys.argv[1])
pickup = json.loads((reports / "pickup.json").read_bytes())
released = json.loads((reports / "released.json").read_bytes())
if (pickup["shelf"], pickup["source_revision"], pickup["reason"]) != ("F6", 16, "verified"):
    raise SystemExit("Installed wheel failed to recall the latest tote assignment")
if released["shelf"] is not None or released["reason"] != "released":
    raise SystemExit("Installed wheel issued a shelf for a released tote")
bench = json.loads((reports / "benchmark.json").read_bytes())
edited = next(r for r in bench["runs"] if (r["width"], r["policy"]) == (32, "edit"))
if (bench["exact_ledger_correct"], edited["totals"]["raw_correct"], edited["totals"]["wrong_issued"]) != (31, 117, 0):
    raise SystemExit("Installed wheel failed to reproduce the benchmark")
PY
mkdir -p "$project_dir/dist"
cp "$smoke_dir"/dist/*.whl "$project_dir/dist/"
