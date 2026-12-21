"""Ask a historical bulletin question or replay the labeled comparison."""

import argparse
import json
import sys

from pydantic import ValidationError

from .benchmark import benchmark
from .ledger import Question, load_ledger
from .workflow import build_workflow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    ask = commands.add_parser("ask")
    ask.add_argument("question")
    for name in ("line", "event", "as-of"):
        ask.add_argument(f"--{name}", required=True)
    commands.add_parser("bench")
    args = vars(parser.parse_args(argv))
    ledger = load_ledger()
    if args.pop("command") == "bench":
        print(json.dumps(benchmark(ledger), indent=2))
        return 0
    try:
        request = Question.model_validate(args)
    except ValidationError as exc:
        print(exc, file=sys.stderr)
        return 2
    answer = build_workflow(ledger).invoke({"request": request})["answer"]
    print(answer.model_dump_json(indent=2))
    return 0
