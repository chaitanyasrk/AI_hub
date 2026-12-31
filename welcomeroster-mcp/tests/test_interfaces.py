import asyncio
import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from mcp import Client, StdioServerParameters
from pydantic import ValidationError

from welcomeroster import cli, server
from welcomeroster.models import Shift, load_shift
from welcomeroster.workflow import build_graph


@pytest.mark.parametrize(
    "mutation",
    [
        lambda x: x["requests"].clear(),
        lambda x: x["requests"].append(x["requests"][0]),
        lambda x: x["guides"].append(x["guides"][0]),
        lambda x: x["guides"][0]["offers"].clear(),
        lambda x: x["requests"][0].update(language="EN "),
        lambda x: x["requests"][0].update(channel="email"),
        lambda x: x["requests"][0].update(topic="  "),
        lambda x: x["requests"][0].update(topic="x" * 241),
        lambda x: x["guides"][0].update(extra_field="unexpected"),
        lambda x: x["requests"][0].update(id=""),
        lambda x: x.update(requests=x["requests"] * 13),
    ],
)
def test_bad_schema(mutation):
    raw = load_shift().model_dump(mode="json")
    mutation(raw)
    with pytest.raises(ValidationError):
        Shift.model_validate(raw)


def test_demo_export_custom_shift_and_plan(tmp_path, capsys):
    cli.main(["demo"])
    raw = json.loads(capsys.readouterr().out)
    raw["requests"] = raw["requests"][:2]
    path = tmp_path / "shift.json"
    path.write_text(json.dumps(raw))
    cli.main(["plan", "--shift", str(path), "--away", "birch"])
    output = json.loads(capsys.readouterr().out)
    assert output["whole_shift"]["covered"] == 1
    assert output["shortage"]["short_by"] == 1


def test_full_benchmark(capsys):
    cli.main(["bench"])
    report = json.loads(capsys.readouterr().out)
    assert (report["count"], report["total_requests"], report["improved_scenarios"]) == (
        32,
        160,
        14,
    )
    assert (report["first_come_covered"], report["whole_shift_covered"]) == (64, 80)
    assert len({tuple(s["away"]) for s in report["scenarios"]}) == 32
    for row in report["scenarios"]:
        assert row["first_come"] <= row["whole_shift"] == 5 - len(row["away"])
        assert row["unavoidable_waits"] == len(row["away"])


@pytest.mark.parametrize("mode", ["missing", "malformed", "unknown_guide"])
def test_cli_errors(tmp_path, capsys, mode):
    path = tmp_path / "missing.json"
    args = ["plan", "--shift", str(path)]
    if mode == "malformed":
        path.write_text("{")
    if mode == "unknown_guide":
        args = ["plan", "--away", "missing"]
    with pytest.raises(SystemExit) as error:
        cli.main(args)
    assert error.value.code == 2
    assert "Invalid shift" in capsys.readouterr().err


def test_stdio_entrypoint():
    with patch.object(server.MCPServer, "run", autospec=True) as runner:
        server.main()
    assert runner.call_args.kwargs == {"transport": "stdio"}


async def exchange(endpoint):
    async with asyncio.timeout(40), Client(endpoint) as client:
        methods = (await client.list_tools()).tools
        assert {t.name for t in methods} == {"example_shift", "plan_shift"}
        assert all(t.annotations.read_only_hint and t.output_schema for t in methods)
        fixture = await client.call_tool("example_shift", {})
        shift = Shift.model_validate(fixture.structured_content)
        assert shift == load_shift()
        for away in ([], ["birch"]):
            args = {"shift": fixture.structured_content}
            if away:
                args["away"] = away
            reply = await client.call_tool("plan_shift", args)
            local = build_graph().invoke({"shift": shift, "away": away})["report"]
            assert not reply.is_error
            assert reply.structured_content == local.model_dump(mode="json")
        bad = await client.call_tool(
            "plan_shift", {"shift": fixture.structured_content, "away": ["missing"]}
        )
        assert bad.is_error


@pytest.mark.parametrize("transport", ["memory", "stdio"])
def test_mcp_protocol(transport):
    endpoint = (
        server.create_server()
        if transport == "memory"
        else StdioServerParameters(command=str(Path(sys.executable).with_name("welcomeroster-mcp")))
    )
    asyncio.run(exchange(endpoint))
