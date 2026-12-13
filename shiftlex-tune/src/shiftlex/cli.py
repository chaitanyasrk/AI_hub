import argparse
import json
from pathlib import Path

from pydantic import ValidationError

from .corpus import load_corpus
from .workflow import run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compare a plant-adapted work-order classifier with its baseline."
    )
    parser.add_argument("--corpus", type=Path, help="Use a JSON array of labeled work orders")
    parser.add_argument("--note", help="Route a new work order after evaluating the candidate")
    args = parser.parse_args(argv)
    try:
        report = run(load_corpus(args.corpus), args.note)
    except (ValidationError, OSError) as exc:
        parser.exit(2, f"Cannot load corpus: {exc}\n")
    print(json.dumps(report, indent=2))
    return 0
