import asyncio
import json
import sys
from pathlib import Path
from unittest.mock import patch

from mcp import Client, StdioServerParameters

from bundlemend import cli, server
from bundlemend.catalog import Plan, load_catalog


def test_cli(capsys):
    assert cli.main(["--selected", "EXPORT", "--frozen", "EXPORT"]) == 0
    assert json.loads(capsys.readouterr().out)["proposal"]["added"] == ["PLUS"]
    assert cli.main(["--selected", "UNKNOWN"]) == 2
    assert "unknown SKU" in capsys.readouterr().err


def test_server_entrypoint():
    with patch.object(server.MCPServer, "run", autospec=True) as launch:
        server.main()
    assert launch.call_args.kwargs == {"transport": "stdio"}


async def exchange(endpoint):
    async with asyncio.timeout(30), Client(endpoint) as session:
        (declaration,) = (await session.list_tools()).tools
        assert declaration.name == "plan_bundle"
        assert declaration.annotations.read_only_hint
        assert declaration.output_schema
        result = await session.call_tool(
            "plan_bundle", {"quote": {"selected": ["EXPORT"], "frozen": ["EXPORT"]}}
        )
        assert not result.is_error
        assert Plan.model_validate(result.structured_content).proposal.added == ("PLUS",)
        error = await session.call_tool("plan_bundle", {"quote": {"selected": ["UNKNOWN"]}})
        assert error.is_error


def test_mcp_in_process():
    asyncio.run(exchange(server.create_server(load_catalog())))


def test_mcp_stdio():
    executable = Path(sys.executable).with_name("bundlemend-mcp")
    asyncio.run(exchange(StdioServerParameters(command=str(executable))))
