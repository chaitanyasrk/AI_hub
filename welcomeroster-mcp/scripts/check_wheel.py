"""Replay the CLI and the actual stdio MCP endpoint from a clean wheel installation."""

import asyncio
import json
import subprocess
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters


def command(*args: str) -> dict:
    result = subprocess.run(
        [str(Path(sys.executable).with_name("welcomeroster")), *args],
        check=True,
        capture_output=True,
        text=True,
        timeout=90,
    )
    return json.loads(result.stdout)


async def main(reports: Path) -> None:
    bench = command("bench")
    if (bench["count"], bench["first_come_covered"], bench["whole_shift_covered"]) != (32, 64, 80):
        raise ValueError("Installed benchmark disagrees with the fixture")
    plan = command("plan", "--away", "birch")
    endpoint = StdioServerParameters(
        command=str(Path(sys.executable).with_name("welcomeroster-mcp"))
    )
    async with asyncio.timeout(40), Client(endpoint) as client:
        shift = await client.call_tool("example_shift", {})
        result = await client.call_tool(
            "plan_shift", {"shift": shift.structured_content, "away": ["birch"]}
        )
        if result.is_error or result.structured_content != plan:
            raise ValueError("Installed MCP endpoint disagrees with the CLI")
    for name, data in (("benchmark", bench), ("absence", plan)):
        (reports / f"{name}.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1])))
