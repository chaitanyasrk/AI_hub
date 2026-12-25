"""Demo, benchmark, and loopback entry points for the shift planner."""

import argparse
import asyncio
import json

import httpx
import uvicorn
from a2a.utils.errors import A2AError

from .calendar import Request
from .coordinator import workflow
from .evaluation import benchmark
from .routing import identify
from .specialist import app_for


def port_number(value: str) -> int:
    port = int(value)
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("port must be in 1..65535")
    return port


async def run(args):
    line_origin = f"http://127.0.0.1:{args.line_port}"
    gauge_origin = f"http://127.0.0.1:{args.gauge_port}"
    if line_origin == gauge_origin:
        raise ValueError("line and gauge require distinct ports")
    mounts = {}
    if args.command != "ask":
        for role, origin in (("line", line_origin), ("gauge", gauge_origin)):
            mounts[origin] = httpx.ASGITransport(app=app_for(role, origin))
    async with httpx.AsyncClient(mounts=mounts, timeout=8, trust_env=False) as http:
        graph = workflow(http, line_origin, gauge_origin)
        if args.command == "bench":
            return await benchmark(graph)
        routing = identify(args.description) if args.description is not None else None
        if routing is not None and routing["sku"] is None:
            return {"status": "needs_sku", "routing": routing}
        request = Request(
            site=args.site,
            sku=routing["sku"] if routing is not None else args.sku,
            start=args.start,
            end=args.end,
            duration=args.duration,
        )
        state = await graph.ainvoke({"request": request})
        return {**state["result"], "routing": routing}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Find a shared line and gauge window on the December 25 fixture shift."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve")
    serve.add_argument("role", choices=("line", "gauge"))
    serve.add_argument("--port", type=port_number, required=True)
    for name in ("demo", "ask", "bench"):
        sub = commands.add_parser(name)
        sub.add_argument("--line-port", type=port_number, default=7841)
        sub.add_argument("--gauge-port", type=port_number, default=7842)
        if name != "bench":
            sub.add_argument("--site", default="NORTH")
            part = sub.add_mutually_exclusive_group()
            part.add_argument("--sku", default="VALVE")
            part.add_argument(
                "--description", help="Match operator wording against the parts glossary"
            )
            sub.add_argument("--start", type=int, default=0)
            sub.add_argument("--end", type=int, default=180)
            sub.add_argument("--duration", type=int, default=45)
    args = parser.parse_args(argv)
    if args.command == "serve":
        uvicorn.run(
            app_for(args.role, f"http://127.0.0.1:{args.port}"), host="127.0.0.1", port=args.port
        )
    else:
        try:
            result = asyncio.run(run(args))
        except (ValueError, A2AError, httpx.HTTPError) as exc:
            parser.exit(2, f"GaugeWindow: {exc}\n")
        print(json.dumps(result, indent=2))
    return 0
