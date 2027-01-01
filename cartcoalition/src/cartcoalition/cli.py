"""Audit a quote book, print an editable example, or run the held-out replay benchmark."""

import argparse
import json
from pathlib import Path

from pydantic import ValidationError

from .evaluation import evaluate
from .models import load_book
from .workflow import build_graph


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    audit = commands.add_parser(
        "audit", help="Explain the bundled partial book or a supplied JSON book"
    )
    audit.add_argument("--book", type=Path)
    demo = commands.add_parser("example", help="Print the synthetic example as editable JSON")
    demo.add_argument("--complete", action="store_true")
    commands.add_parser("bench", help="Evaluate 41 hidden-receipt cases")
    args = parser.parse_args(argv)
    try:
        if args.command == "bench":
            result = evaluate()
        elif args.command == "example":
            result = load_book(complete=args.complete).model_dump(mode="json")
        else:
            result = build_graph().invoke({"book": load_book(args.book)})["report"]
    except ValidationError as exc:
        parser.exit(
            2,
            f"Invalid quote book: {exc.errors(include_input=False, include_url=False)[0]['msg']}\n",
        )
    except OSError as exc:
        parser.exit(2, f"Cannot read quote book: {exc}\n")
    print(json.dumps(result, indent=2))
