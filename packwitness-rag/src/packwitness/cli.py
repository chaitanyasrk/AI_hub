"""Check a packaging claim, export the example register or compare evidence policies."""

import argparse
import json
from pathlib import Path

from pydantic import ValidationError

from .evaluation import benchmark
from .models import MODES, Query, load_register
from .retrieval import Index
from .workflow import build_graph


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    ask = sub.add_parser("ask", help="Check one lot and packaging attribute")
    ask.add_argument("lot")
    ask.add_argument("attribute")
    ask.add_argument("question")
    ask.add_argument("--register", type=Path)
    ask.add_argument("--mode", choices=MODES, default="register")
    bench = sub.add_parser("bench", help="Replay all labeled packaging checks")
    for command in (ask, bench):
        command.add_argument("-k", type=int, choices=range(1, 33), default=3, metavar="1..32")
    sub.add_parser("example", help="Export the bundled register as editable JSON")
    args = parser.parse_args(argv)
    try:
        register = load_register(getattr(args, "register", None))
        if args.command == "example":
            result = register.model_dump(mode="json")
        else:
            graph = build_graph(Index(register))
            if args.command == "bench":
                result = benchmark(graph, args.k)
            else:
                query = Query(
                    lot=args.lot, attribute=args.attribute, question=args.question, k=args.k
                )
                result = graph.invoke({"query": query, "mode": args.mode})["report"]
    except ValidationError as exc:
        parser.exit(
            2, f"Invalid input: {exc.errors(include_input=False, include_url=False)[0]['msg']}\n"
        )
    except OSError as exc:
        parser.exit(2, f"Cannot read register: {exc}\n")
    print(json.dumps(result, indent=2, allow_nan=False))
