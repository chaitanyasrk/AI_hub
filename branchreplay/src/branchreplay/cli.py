"""Run a withdrawal experiment or compare fixture scenarios from the installed wheel."""

import argparse
import json
import sys
from pathlib import Path

from .corpus import Corpus, load
from .model import train
from .workflow import audit, workflow


def mislabeled(corpus: Corpus) -> frozenset[str]:
    return frozenset(row.id for row in corpus.tuning if row.id.startswith("MIS-"))


def benchmark() -> dict:
    corpus = load()
    baseline = train(corpus)
    graph = workflow()
    scenarios = {
        "no-op": frozenset(),
        "mislabeled-batch": mislabeled(corpus),
        "last-slice": frozenset(["T030"]),
        "two-shards": frozenset(["T000", "T231"]),
        "whole-slice": frozenset(r.id for r in corpus.tuning if (r.shard, r.slice) == (2, 2)),
        "all-tuning": frozenset(r.id for r in corpus.tuning),
    }
    return {
        name: graph.invoke(
            {"before": baseline, "corpus": corpus, "ids": ids, "message": "leafprint slip"}
        )["report"]
        for name, ids in scenarios.items()
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit selective retraining of a synthetic bank ticket router."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", help="Run one comparison")
    demo.add_argument("--corpus", type=Path, help="JSON corpus in the packaged fixture format")
    demo.add_argument(
        "--withdraw",
        nargs="*",
        metavar="ID",
        help="Tuning row IDs to withdraw; an empty list exercises a no-op",
    )
    demo.add_argument("--message", default="leafprint slip")
    commands.add_parser("bench", help="Evaluate six built-in withdrawal scenarios")
    args = parser.parse_args(argv)
    try:
        if args.command == "bench":
            report = benchmark()
        else:
            corpus = load(args.corpus)
            ids = mislabeled(corpus) if args.withdraw is None else frozenset(args.withdraw)
            report = audit(corpus, ids, args.message)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"BranchReplay: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 0
