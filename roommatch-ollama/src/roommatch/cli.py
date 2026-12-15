import argparse
import json
from pathlib import Path

from httpx import HTTPError
from ollama import ResponseError

from .benchmark import SEMANTIC_FLOOR, evaluate
from .domain import Ledger, Report, Suite, read
from .embeddings import MODEL, provider
from .matching import semantic, workflow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Suggest open facilities tickets for staff review."
    )
    commands = parser.add_subparsers(dest="cmd", required=True)
    match = commands.add_parser("match")
    match.add_argument("--site", required=True)
    match.add_argument("--room", required=True)
    match.add_argument("text")
    bench = commands.add_parser("bench")
    bench.add_argument("--cases", type=Path)
    for command, default in ((match, "live"), (bench, "replay")):
        command.add_argument("--backend", choices=["live", "replay"], default=default)
        command.add_argument("--tickets", type=Path)
    args = parser.parse_args(argv)
    try:
        ledger = read(Ledger, "tickets.json", args.tickets)
        embed = provider(args.backend)
        if args.cmd == "bench":
            result = {"modes": evaluate(ledger, read(Suite, "cases.json", args.cases), embed)}
        else:
            report = Report(site=args.site, room=args.room, text=args.text)
            result = workflow(ledger, semantic(embed), floor=SEMANTIC_FLOOR).invoke(
                {"report": report}
            )["result"]
    except (ValueError, OSError, ResponseError, HTTPError) as exc:
        parser.exit(2, f"RoomMatch: {exc}\n")
    print(
        json.dumps({"backend": args.backend, "model": MODEL, **result}, indent=2, allow_nan=False)
    )
    return 0
