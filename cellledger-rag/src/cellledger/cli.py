"""Look up one archive request or replay the labeled benchmark."""

import argparse
import json
from pathlib import Path

from .evaluation import cases, evaluate
from .search import FIELDS
from .sheet import load_sheet
from .workflow import build_graph


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    ask = subs.add_parser("ask", help="Look up a district, branch, record and intake channel")
    ask.add_argument("question")
    ask.add_argument("--sheet", type=Path, help="Routing worksheet in the documented JSON format")
    ask.add_argument("--view", choices=tuple(FIELDS), default="both")
    subs.add_parser("bench", help="Compare four header indexes on the packaged worksheet")
    args = parser.parse_args(argv)
    try:
        graph = build_graph(load_sheet(getattr(args, "sheet", None)))
        if args.command == "ask":
            result = graph.invoke({"question": args.question, "view": args.view})["result"]
        else:
            result = evaluate(graph, cases())
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Invalid request or worksheet: {exc}\n")
    print(json.dumps(result, indent=2))
