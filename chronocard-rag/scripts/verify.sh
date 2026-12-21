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
cli="$smoke_dir/venv/bin/chronocard"
"$cli" ask 'Which label card?' --line PACK-1 --event 2026-12-10T09:30:00Z --as-of 2026-12-13T10:00:00Z > "$project_dir/reports/backdated.json"
"$cli" ask 'Which tote tag?' --line PACK-1 --event 2026-12-12T00:00:00Z --as-of 2026-12-14T00:00:00Z > "$project_dir/reports/gap.json"
"$cli" bench > "$project_dir/reports/benchmark.json"
"$smoke_dir/venv/bin/python" -I - "$project_dir/reports" <<'PY'
import json
import sys
from pathlib import Path

reports = Path(sys.argv[1])
backdated = json.loads((reports / "backdated.json").read_bytes())
gap = json.loads((reports / "gap.json").read_bytes())
bench = json.loads((reports / "benchmark.json").read_bytes())
if backdated["text"] != "PACK-1: The changeover log uses label card LC-14. [LC-R2/LC-14]":
    raise SystemExit("Installed wheel cited an incorrect label card or edition")
if (gap["status"], gap["edition"], gap["passage"]) != ("no_period", "TAG-R2", None):
    raise SystemExit("Installed wheel filled a gap with an obsolete bulletin")
scores = {mode: results["exact"] for mode, results in bench.items()}
if scores != {"both_clocks": 24, "event_only": 12, "publication_only": 17}:
    raise SystemExit("Installed wheel did not reproduce the labeled benchmark")
PY
mkdir -p "$project_dir/dist"
cp "$smoke_dir"/dist/*.whl "$project_dir/dist/"
