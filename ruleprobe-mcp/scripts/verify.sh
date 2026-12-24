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
cli="$smoke_dir/venv/bin/ruleprobe"
"$cli" bench > "$project_dir/reports/benchmark.json"
"$cli" demo cart-inclusive-extended > "$project_dir/reports/identified.json"
"$cli" plan --observed CONTROL=2000 --observed AT-BREAK=8000 --observed CART-EXACT=4200 > "$project_dir/reports/conflict.json"
"$smoke_dir/venv/bin/python" -I - "$project_dir/reports" <<'PY'
import asyncio
import json
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

reports = Path(sys.argv[1])
runs = json.loads((reports / "benchmark.json").read_bytes())["policies"]
if [(runs[p]["identified"], runs[p]["total_quotes"]) for p in ("fixed", "greedy", "lookahead")] != [(8, 24), (8, 20), (8, 18)]:
    raise SystemExit("Installed wheel disagrees with recorded benchmark")
demo = json.loads((reports / "identified.json").read_bytes())
if demo["plan"]["candidates"] != ["cart-inclusive-extended"] or len(demo["observations"]) != 2:
    raise SystemExit("Installed wheel failed example diagnosis")
conflict = json.loads((reports / "conflict.json").read_bytes())
if conflict["status"] != "inconsistent" or {x["probe"] for x in conflict["conflict"]} != {"AT-BREAK", "CART-EXACT"}:
    raise SystemExit("Installed wheel failed to isolate the conflicting evidence")

async def probe():
    endpoint = StdioServerParameters(command=str(Path(sys.executable).with_name("ruleprobe-mcp")))
    async with asyncio.timeout(30), Client(endpoint) as client:
        methods = (await client.list_tools()).tools
        if {t.name for t in methods} != {"next_quote", "quote_menu"}:
            raise SystemExit("Installed MCP server failed tool discovery")
        output = await client.call_tool("next_quote", {"request": {"observations": demo["observations"]}})
        if output.is_error or output.structured_content != demo["plan"]:
            raise SystemExit("MCP response disagrees with the CLI")

asyncio.run(probe())
PY
mkdir -p "$project_dir/dist"
cp "$smoke_dir"/dist/*.whl "$project_dir/dist/"
