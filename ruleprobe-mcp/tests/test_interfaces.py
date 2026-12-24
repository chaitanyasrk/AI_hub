import asyncio
import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from mcp import Client, StdioServerParameters

from ruleprobe import cli, server
from ruleprobe.planner import Plan
from ruleprobe.pricing import Menu, load_menu


def test_bench_and_demo(capsys):
    assert cli.main(["bench"]) == 0
    result = json.loads(capsys.readouterr().out)["policies"]
    assert [(r["identified"], r["total_quotes"], r["worst_quotes"]) for r in result.values()] == [
        (8, 24, 3),
        (8, 20, 3),
        (8, 18, 3),
    ]
    assert cli.main(["demo", "cart-inclusive-extended"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["observations"] == [
        {"probe": "EXACT-FRACTION", "net_cents": 8785},
        {"probe": "CART-CROSS", "net_cents": 2800},
    ]
    assert result["plan"]["candidates"] == ["cart-inclusive-extended"]


def test_menu_plan_and_errors(capsys):
    assert cli.main(["menu"]) == 0
    assert Menu.model_validate_json(capsys.readouterr().out) == load_menu()
    assert cli.main(["plan", "--observed", "CONTROL=2000", "--allow", "CONTROL"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "indistinguishable"
    for x in ("CONTROL", "CONTROL=dollars", "UNKNOWN=100"):
        assert cli.main(["plan", "--observed", x]) == 2
        out = capsys.readouterr()
        assert not out.out and out.err


def test_server_starts_stdio():
    with patch.object(server.MCPServer, "run", autospec=True) as run:
        server.main()
    assert run.call_args.kwargs == {"transport": "stdio"}


async def exchange(endpoint):
    async with asyncio.timeout(30), Client(endpoint) as client:
        available = (await client.list_tools()).tools
        assert {t.name for t in available} == {"quote_menu", "next_quote"}
        assert all(t.annotations.read_only_hint and t.output_schema for t in available)
        data = await client.call_tool("quote_menu", {})
        assert Menu.model_validate(data.structured_content) == load_menu()
        result = await client.call_tool(
            "next_quote",
            {"request": {"observations": [{"probe": "EXACT-FRACTION", "net_cents": 8785}]}},
        )
        assert not result.is_error
        assert Plan.model_validate(result.structured_content).next_quote.quote.id == "CART-CROSS"
        bad = await client.call_tool("next_quote", {"request": {"allowed": ["UNKNOWN"]}})
        assert bad.is_error


@pytest.mark.parametrize("mode", ["memory", "stdio"])
def test_mcp_exchange(mode):
    executable = Path(sys.executable).with_name("ruleprobe-mcp")
    endpoint = (
        server.create_server(load_menu())
        if mode == "memory"
        else StdioServerParameters(command=str(executable))
    )
    asyncio.run(exchange(endpoint))
