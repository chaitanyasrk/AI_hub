"""Local ticket suggestions and a Databricks-compatible evaluation entry point."""

import argparse
import json
import sys

from pydantic import ValidationError

from .evaluation import evaluate
from .model import Message, Policy, Router, load_corpus
from .workflow import build_workflow


def job() -> None:
    """Databricks Python wheel task entry point."""
    corpus = load_corpus()
    print(json.dumps(evaluate(corpus, Router.fit(corpus), Policy().target), indent=2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    ask = commands.add_parser("route")
    ask.add_argument("text")
    ask.add_argument("--method", choices=("pooled", "per_queue"), default="pooled")
    for cmd in (ask, commands.add_parser("bench")):
        cmd.add_argument("--target", type=int, default=80)
    args = parser.parse_args(argv)
    try:
        policy = Policy(target=args.target, method=getattr(args, "method", "pooled"))
        message = Message(text=args.text) if args.command == "route" else None
    except ValidationError as exc:
        print(exc, file=sys.stderr)
        return 2
    corpus = load_corpus()
    router = Router.fit(corpus)
    if message is None:
        record = evaluate(corpus, router, policy.target)
    else:
        decision = build_workflow(router, policy).invoke({"message": message})["decision"]
        record = {"policy": policy.model_dump(), **decision.model_dump()}
    print(json.dumps(record, indent=2))
    return 0
