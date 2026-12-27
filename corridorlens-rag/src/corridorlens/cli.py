"""Run a cited route query or reproduce the campus benchmark."""

import argparse
import json
import sys
from pathlib import Path

from .campus import Request, load
from .evaluation import benchmark
from .workflow import workflow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Find cited visitor routes in a fictional clinic.")
    modes = parser.add_subparsers(dest="command", required=True)
    ask = modes.add_parser("ask")
    ask.add_argument("--from", dest="origin", required=True)
    ask.add_argument("--to", dest="destination", required=True)
    ask.add_argument("--depart", required=True, help="Campus-local time, HH:MM")
    ask.add_argument("--step-free", action="store_true")
    ask.add_argument("--campus", type=Path, help="Use another JSON campus notice collection")
    modes.add_parser("bench")
    args = parser.parse_args(argv)
    try:
        if args.command == "bench":
            report = benchmark()
        else:
            request = Request(
                origin=args.origin,
                destination=args.destination,
                depart=args.depart,
                step_free=args.step_free,
            )
            report = workflow(load(args.campus)).invoke({"request": request})["report"]
    except (OSError, ValueError) as exc:
        print(f"CorridorLens: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0
