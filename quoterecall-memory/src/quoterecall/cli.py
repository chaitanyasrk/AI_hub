import argparse
import json
import sqlite3
from pathlib import Path

from pydantic import TypeAdapter

from .bench import benchmark
from .domain import Event, Scope, fixture
from .ledger import ingest
from .workflow import recall_tool, workflow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Recall a confirmed CPQ amendment term.")
    commands = parser.add_subparsers(dest="command", required=True)
    load = commands.add_parser(
        "ingest", help="Import a batch of events or the fictional demo ledger."
    )
    load.add_argument("--events", type=Path)
    ask = commands.add_parser("ask", help="Recall a term in the selected quote-line context.")
    for command in (load, ask):
        command.add_argument("--db", type=Path, required=True)
    for key in ("tenant", "quote", "line"):
        ask.add_argument("--" + key, required=True)
    ask.add_argument("--at", type=int, required=True, help="Inclusive source revision.")
    ask.add_argument("question")
    commands.add_parser("bench", help="Compare latest mention and confirmed memory.")
    args = parser.parse_args(argv)
    try:
        if args.command == "bench":
            result = benchmark()
        elif args.command == "ingest":
            data = args.events.read_bytes() if args.events else fixture("events.json")
            events = TypeAdapter(list[Event]).validate_json(data)
            result = {"inserted": ingest(args.db, events), "received": len(events)}
        else:
            scope = Scope(tenant=args.tenant, quote=args.quote, line=args.line, at=args.at)
            result = recall_tool(workflow(args.db), scope).invoke({"question": args.question})
    except (OSError, ValueError, sqlite3.Error) as exc:
        parser.exit(2, f"QuoteRecall: {exc}\n")
    print(json.dumps(result, indent=2))
    return 0
