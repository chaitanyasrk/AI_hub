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
"$smoke_dir/venv/bin/bundlemend" --selected EXPORT --frozen EXPORT > "$project_dir/reports/fewest-edits.json"
"$smoke_dir/venv/bin/bundlemend" --selected EXPORT --frozen EXPORT --objective lowest_price > "$project_dir/reports/lowest-price.json"
"$smoke_dir/venv/bin/bundlemend" --selected EXPORT --frozen EXPORT PLUS GATE LOCAL > "$project_dir/reports/conflict.json"
"$smoke_dir/venv/bin/python" -I - "$project_dir/reports" <<'PY'
import asyncio
import json
from pathlib import Path
import sys

from mcp import Client, StdioServerParameters

reports = Path(sys.argv[1])
edits = json.loads((reports / "fewest-edits.json").read_bytes())
price = json.loads((reports / "lowest-price.json").read_bytes())
blocked = json.loads((reports / "conflict.json").read_bytes())
if (edits["proposal"]["added"], edits["proposal"]["total_cents"]) != (["PLUS"], 14000):
    raise SystemExit("Installed wheel produced an incorrect minimum-edit repair")
if (price["proposal"]["added"], price["proposal"]["total_cents"]) != (["AUDIT", "CORE", "GATE"], 7500):
    raise SystemExit("Installed wheel produced an incorrect minimum-price repair")
expected = {"rules": ["EXPORT-PATH"], "must_select": ["EXPORT"], "must_omit": ["GATE", "PLUS"]}
if blocked["status"] != "blocked" or blocked["conflict"] != expected:
    raise SystemExit("Installed wheel produced an incorrect conflict explanation")

async def check_stdio():
    endpoint = StdioServerParameters(command=str(Path(sys.executable).with_name("bundlemend-mcp")))
    async with asyncio.timeout(30), Client(endpoint) as client:
        declaration, = (await client.list_tools()).tools
        output = await client.call_tool("plan_bundle", {"quote": {"selected": ["EXPORT"], "frozen": ["EXPORT"]}})
        if declaration.name != "plan_bundle" or output.is_error or output.structured_content != edits:
            raise SystemExit("Installed MCP tool disagreed with the CLI")

asyncio.run(check_stdio())
PY
mkdir -p "$project_dir/dist"
cp "$smoke_dir"/dist/*.whl "$project_dir/dist/"
