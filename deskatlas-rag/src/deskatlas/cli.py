import argparse
import json
from datetime import date
from pathlib import Path

from pydantic import ValidationError

from .handbook import load_handbook
from .workflow import build_workflow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Find a citable section in a clinic operations handbook."
    )
    parser.add_argument("--campus", required=True)
    parser.add_argument("--as-of", type=date.fromisoformat, required=True, metavar="YYYY-MM-DD")
    parser.add_argument("--handbook", type=Path)
    parser.add_argument("question")
    args = parser.parse_args(argv)
    try:
        graph = build_workflow(load_handbook(args.handbook))
    except (OSError, ValidationError) as exc:
        parser.exit(2, f"Invalid handbook: {exc}\n")
    result = graph.invoke({"campus": args.campus, "as_of": args.as_of, "question": args.question})[
        "result"
    ]
    print(json.dumps(result, indent=2))
    return 0
