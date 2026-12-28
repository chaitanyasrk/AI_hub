"""Preview the policy, audit an external proposal, or reproduce a local generation."""

import argparse
import json
import sys
from pathlib import Path

import httpx

from .benchmark import benchmark
from .generate import generate
from .pricing import Scenario, allocate, scenarios
from .workflow import graph


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate a synthetic quote's header discount.")
    modes = parser.add_subparsers(dest="command", required=True)
    modes.add_parser("bench")
    for name in ("quote", "audit", "generate"):
        sub = modes.add_parser(name)
        choice = sub.add_mutually_exclusive_group()
        choice.add_argument("--example", default="floor", choices=sorted(scenarios()))
        choice.add_argument("--scenario-file", type=Path)
        if name != "quote":
            sub.add_argument("--mode", choices=("direct", "delegate"), default="direct")
        if name == "audit":
            sub.add_argument("--draft", type=Path, required=True)
        if name == "generate":
            sub.add_argument("--model", required=True)
            sub.add_argument("--port", type=int, default=11434)
    args = parser.parse_args(argv)
    code = 0
    try:
        if args.command == "bench":
            report = benchmark()
        else:
            s = (
                Scenario.model_validate_json(args.scenario_file.read_bytes())
                if args.scenario_file
                else scenarios()[args.example]
            )
            if args.command == "quote":
                report = allocate(s.quote, s.confirmed).model_dump(mode="json")
            else:
                if args.command == "generate":
                    if not 1 <= args.port <= 65535:
                        raise ValueError("port must be in 1..65535")
                    raw = generate(s, args.mode, args.model, args.port)
                else:
                    raw = args.draft.read_text()
                report = graph().invoke({"scenario": s, "mode": args.mode, "raw": raw})["output"]
                report["raw"] = raw
                code = int(report["decision"] == "review")
    except (OSError, ValueError, TypeError, httpx.HTTPError) as exc:
        print(f"CentShare: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return code
