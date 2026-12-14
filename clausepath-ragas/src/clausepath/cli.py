import argparse
import json
from pathlib import Path

from .catalog import Catalog, Suite, load
from .evaluation import run_benchmark
from .retrieval import MODES, build_graph


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Retrieve and evaluate linked banking support procedures."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    search = sub.add_parser("search")
    search.add_argument("question")
    search.add_argument("--mode", choices=MODES, default="matched-links")
    bench = sub.add_parser("bench")
    bench.add_argument("--suite", type=Path)
    for cmd in (search, bench):
        cmd.add_argument("--catalog", type=Path)
        cmd.add_argument("--limit", type=int, default=3)
    args = parser.parse_args(argv)
    try:
        catalog = load(Catalog, "catalog.json", args.catalog)
        if args.command == "bench":
            result = run_benchmark(catalog, load(Suite, "cases.json", args.suite), args.limit)
        else:
            result_ids = build_graph(catalog).invoke(
                {"mode": args.mode, "question": args.question, "limit": args.limit}
            )["ids"]
            cards = {card.id: card for card in catalog.cards}
            result = {
                "mode": args.mode,
                "evidence": [cards[i].model_dump(exclude={"links"}) for i in result_ids],
            }
    except (OSError, ValueError) as exc:
        parser.exit(2, f"ClausePath: {exc}\n")
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0
