"""Plan a sandbox quote, replay one possible configuration or compare policies."""

import argparse
import json
import sys

from .evaluation import benchmark, build_replay, load_receipts
from .planner import Planner, Receipt, Request
from .pricing import load_menu
from .workflow import build_tool


def observation(token: str) -> Receipt:
    code, amount = token.split("=", maxsplit=1)
    return Receipt(probe=code, net_cents=int(amount))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    plan = sub.add_parser("plan")
    plan.add_argument("--observed", action="append", default=[], metavar="QUOTE=CENTS")
    demo = sub.add_parser("demo")
    demo.add_argument("profile", choices=sorted(load_receipts()))
    for cmd in (plan, demo):
        cmd.add_argument("--allow", action="append", metavar="QUOTE")
        cmd.add_argument("--remaining", type=int, default=8)
        cmd.add_argument("--policy", choices=("lookahead", "greedy", "fixed"), default="lookahead")
    sub.add_parser("bench")
    sub.add_parser("menu")
    args = parser.parse_args(argv)
    menu = load_menu()
    planner = Planner(menu)
    tool = build_tool(planner)
    try:
        if args.command == "menu":
            result = menu.model_dump()
        elif args.command == "bench":
            result = benchmark(build_replay(tool))
        else:
            request = Request(
                remaining=args.remaining,
                allowed=args.allow,
                policy=args.policy,
                observations=tuple(observation(x) for x in getattr(args, "observed", [])),
            )
            if args.command == "demo":
                state = build_replay(tool).invoke(
                    {"request": request, "recorded": load_receipts()[args.profile]}
                )
                result = {
                    "observations": [r.model_dump() for r in state["request"].observations],
                    "plan": state["plan"].model_dump(),
                }
            else:
                result = tool.invoke({"request": request.model_dump()}).model_dump()
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0
