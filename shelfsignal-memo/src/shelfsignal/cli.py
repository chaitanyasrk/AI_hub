import argparse
import json
from pathlib import Path

from .benchmark import benchmark
from .memory import Snapshot
from .models import Ledger, Scan, Settings, fixture
from .workflow import pickup_tool


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Recall a clinic supply tote pickup shelf.")
    commands = parser.add_subparsers(dest="command", required=True)
    recall = commands.add_parser("recall")
    recall.add_argument("cue", nargs=3, metavar="TOKEN")
    recall.add_argument("--ledger", type=Path)
    recall.add_argument("--site", default="CEDAR")
    recall.add_argument(
        "--at", type=int, help="Inclusive revision, defaulting to the latest at this site."
    )
    recall.add_argument("--width", type=int, default=32)
    recall.add_argument("--seed", type=int, default=23)
    recall.add_argument("--policy", choices=["append", "edit"], default="edit")
    commands.add_parser("bench")
    args = parser.parse_args(argv)
    try:
        if args.command == "bench":
            result = benchmark()
        else:
            ledger = Ledger.model_validate_json(
                args.ledger.read_bytes() if args.ledger else fixture("ledger.json")
            )
            cutoff = args.at
            if cutoff is None:
                cutoff = max((e.revision for e in ledger.events if e.site == args.site), default=0)
            settings = Settings(
                site=args.site, at=cutoff, width=args.width, seed=args.seed, policy=args.policy
            )
            scan = Scan(cue=args.cue)
            result = pickup_tool(Snapshot(ledger, settings)).invoke(scan.model_dump())
    except (ValueError, OSError) as exc:
        parser.exit(2, f"ShelfSignal: {exc}\n")
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0
