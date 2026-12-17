import argparse
import json
from pathlib import Path

from openai import APIError

from .evaluation import benchmark, examples, extractor_for
from .models import Receipt
from .workflow import workflow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Reconcile packing slip quantities and their citations."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check")
    group = check.add_mutually_exclusive_group()
    group.add_argument("--example", choices=examples().keys(), default="two-skus")
    group.add_argument("--input", type=Path)
    check.add_argument(
        "--backend", choices=["replay", "foundry", "ollama", "rules"], default="replay"
    )
    bench = commands.add_parser("bench")
    bench.add_argument("--backend", choices=["replay", "ollama", "foundry"], default="replay")
    args = parser.parse_args(argv)
    try:
        if args.command == "bench":
            result = benchmark(args.backend)
        else:
            receipt = (
                Receipt.model_validate_json(args.input.read_bytes())
                if args.input
                else examples()[args.example].receipt
            )
            extractor = extractor_for(args.backend)
            result = workflow(extractor).invoke({"receipt": receipt})["result"]
    except (ValueError, OSError) as exc:
        parser.exit(2, f"DockProof: {exc}\n")
    except APIError as exc:
        parser.exit(2, f"DockProof: model service request failed ({type(exc).__name__}).\n")
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0
