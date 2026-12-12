import argparse
import asyncio
import json

import httpx
import uvicorn
from a2a.utils.errors import A2AError

from .coordinator import workflow
from .pricing import LineChange
from .specialist import app_for


async def run(args, origin: str):
    line = LineChange(sku=args.sku, before=args.before, after=args.after)
    transport = httpx.ASGITransport(app=app_for(origin)) if args.command == "demo" else None
    async with httpx.AsyncClient(transport=transport, timeout=8, trust_env=False) as http:
        answer = await workflow(http, origin).ainvoke({"question": args.question, "line": line})
    print(json.dumps(answer["result"], indent=2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Explain a fictional CPQ volume-tier change over A2A."
    )
    modes = parser.add_subparsers(dest="command", required=True)
    for command in ("demo", "serve", "ask"):
        sub = modes.add_parser(command)
        sub.add_argument("--port", type=int, default=7831)
        if command != "serve":
            sub.add_argument("--sku", default="SENSOR-KIT")
            sub.add_argument("--before", type=int, default=8)
            sub.add_argument("--after", type=int, default=12)
            sub.add_argument("--question", default="Explain volume pricing")
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("Port must be between 1 and 65535")
    origin = f"http://127.0.0.1:{args.port}"
    if args.command == "serve":
        uvicorn.run(app_for(origin), host="127.0.0.1", port=args.port)
    else:
        try:
            asyncio.run(run(args, origin))
        except (A2AError, ValueError, httpx.HTTPError) as exc:
            parser.exit(2, f"TierRelay: {exc}\n")
    return 0
