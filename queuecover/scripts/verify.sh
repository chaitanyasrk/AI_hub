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
"$smoke_dir/venv/bin/queuecover" route 'sent cash to mate still waiting' --method per_queue > "$project_dir/reports/mobile-ticket.json"
"$smoke_dir/venv/bin/queuecover_eval" > "$project_dir/reports/evaluation.json"
cd "$project_dir"
dbcli=$(bash scripts/cli-tool.sh "$smoke_dir/cli")
"$dbcli" bundle schema > "$smoke_dir/schema.json"
uv run --locked python - "$smoke_dir" <<'PY'
import json
import sys
import tomllib
from pathlib import Path

import jsonschema_rs
import yaml

scratch = Path(sys.argv[1])
read = lambda path: json.loads(path.read_bytes())
bundle = yaml.safe_load(Path("databricks.yml").read_bytes())
jsonschema_rs.validate(read(scratch / "schema.json"), bundle)
job = bundle["resources"]["jobs"]["evaluate_routes"]
task, = job["tasks"]
environment, = job["environments"]
package = tomllib.loads(Path("pyproject.toml").read_text())["project"]
wheel, = environment["spec"]["dependencies"]
if not (scratch / wheel).is_file() or task["environment_key"] != environment["environment_key"]:
    raise SystemExit("Job environment does not reference the built wheel")
spec = task["python_wheel_task"]
if spec["package_name"] != package["name"] or package["scripts"][spec["entry_point"]] != "queuecover.cli:job":
    raise SystemExit("Job entry point disagrees with package metadata")
report = read(Path("reports/evaluation.json"))
mobile = report["policies"]["per_queue"]["channels"]["mobile"]["overall"]
if (mobile["suggested"], mobile["reviewed"], mobile["wrong_suggestions"]) != (7, 13, 0):
    raise SystemExit("Packaged evaluator failed to reproduce the mobile result")
answer = read(Path("reports/mobile-ticket.json"))
if (answer["action"], answer["candidates"]) != ("review", ["cash_machine", "transfer_trace"]):
    raise SystemExit("Packaged router failed the mobile ambiguity example")
PY
mkdir -p "$project_dir/dist"
cp "$smoke_dir"/dist/*.whl "$project_dir/dist/"
