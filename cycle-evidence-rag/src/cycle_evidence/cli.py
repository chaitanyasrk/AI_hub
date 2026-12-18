import argparse
import json
from pathlib import Path

from .benchmark import benchmark, run_case
from .brief import render
from .models import Archive, Case, fixture


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Assemble source-linked evidence for recurring charge disputes."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    trace = commands.add_parser("trace")
    inputs = trace.add_mutually_exclusive_group()
    inputs.add_argument("--example", default="two-months")
    inputs.add_argument("--case", type=Path)
    trace.add_argument("--archive", type=Path)
    trace.add_argument("--text", action="store_true", help="Print a cited handoff note.")
    trace.add_argument("--mode", choices=["flat", "flat_wide", "linked"], default="linked")
    bench = commands.add_parser("bench")
    destinations = bench.add_mutually_exclusive_group()
    destinations.add_argument("--track-db", type=Path)
    destinations.add_argument("--databricks-experiment-id")
    args = parser.parse_args(argv)
    try:
        if args.command == "trace":
            archive = Archive.model_validate_json(
                args.archive.read_bytes() if args.archive else fixture("archive.json")
            )
            if args.case:
                case = Case.model_validate_json(args.case.read_bytes())
            else:
                choices = {r["name"]: r["case"] for r in json.loads(fixture("cases.json"))}
                if args.example not in choices:
                    raise ValueError("Unknown example. Choose one of " + ", ".join(choices))
                case = Case.model_validate(choices[args.example])
            output = run_case(archive, case, args.mode)
        else:
            output = benchmark()
            if args.track_db or args.databricks_experiment_id:
                from .tracking import log_benchmark

                uri = "sqlite:///" + str(args.track_db.resolve()) if args.track_db else "databricks"
                output["mlflow_run_id"] = log_benchmark(
                    output, uri, args.databricks_experiment_id or "0"
                )
    except (ValueError, OSError) as exc:
        parser.exit(2, f"CycleEvidence: {exc}\n")
    if args.command == "trace" and args.text:
        print(render(output))
    else:
        print(json.dumps(output, indent=2, allow_nan=False))
    return 0
