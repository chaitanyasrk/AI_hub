"""Inspect the demo shift, compare plans, or replay every guide-absence combination."""

import argparse
import json
from pathlib import Path

from .evaluation import benchmark
from .models import load_shift
from .workflow import build_graph


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo", help="Print the bundled shift as editable JSON")
    plan = commands.add_parser("plan", help="Compare plans for one simultaneous shift")
    plan.add_argument("--shift", type=Path)
    plan.add_argument("--away", action="append", default=[], metavar="GUIDE")
    commands.add_parser("bench", help="Replay all 32 absence combinations")
    args = parser.parse_args(argv)
    try:
        if args.command == "bench":
            result = benchmark()
        elif args.command == "demo":
            result = load_shift().model_dump(mode="json")
        else:
            shift = load_shift(args.shift)
            result = (
                build_graph()
                .invoke({"shift": shift, "away": args.away})["report"]
                .model_dump(mode="json")
            )
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Invalid shift: {exc}\n")
    print(json.dumps(result, indent=2))
