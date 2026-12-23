"""Evaluate a candidate handoff, replay the benchmark or generate a local draft."""

import argparse
import json
import sys
from pathlib import Path

import httpx

from .benchmark import benchmark, cases, check, sessions
from .ledger import Session
from .local_model import generate
from .workflow import workflow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("bench")
    demo = sub.add_parser("case")
    demo.add_argument("name", choices=sorted(cases()))
    audit = sub.add_parser("audit")
    audit.add_argument("--draft", type=Path, required=True)
    live = sub.add_parser("generate")
    live.add_argument("--model", default="qwen2.5:0.5b")
    live.add_argument("--port", type=int, default=11434)
    for cmd in (audit, live):
        source = cmd.add_mutually_exclusive_group(required=True)
        source.add_argument("--example", choices=sorted(sessions()))
        source.add_argument("--session-file", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "bench":
            result = benchmark()
            rc = int(result["correct_decisions"] != len(result["cases"]))
        else:
            if args.command == "case":
                c = cases()[args.name]
                session = sessions()[c.session]
                raw = c.draft.model_dump_json()
            else:
                session = (
                    Session.model_validate_json(args.session_file.read_bytes())
                    if args.session_file
                    else sessions()[args.example]
                )
                raw = (
                    args.draft.read_text(encoding="utf-8")
                    if args.command == "audit"
                    else generate(session, args.model, args.port)
                )
            result = check(workflow(), session, raw)
            rc = int(result["audit"]["decision"] != "pass")
    except (OSError, ValueError, httpx.HTTPError, KeyError, IndexError, TypeError) as exc:
        print(f"Could not evaluate handoff: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return rc
