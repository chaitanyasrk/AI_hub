"""Read a synthetic quote from command-line options and print the proposal."""

import argparse
import sys

from .catalog import load_catalog
from .workflow import build_tool


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selected", nargs="*", default=[], metavar="SKU")
    parser.add_argument("--frozen", nargs="*", default=[], metavar="SKU")
    parser.add_argument(
        "--objective", choices=("fewest_edits", "lowest_price"), default="fewest_edits"
    )
    options = parser.parse_args(argv)
    try:
        plan = build_tool(load_catalog()).invoke(vars(options))
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(plan.model_dump_json(indent=2))
    return 0
