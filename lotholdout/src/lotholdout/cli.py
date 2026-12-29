"""Run the packaged benchmark or an exported line snapshot and emit a JSON report."""

import argparse
import json
from importlib.resources import files
from pathlib import Path

from pydantic import ValidationError

from .schema import Snapshot
from .workflow import build_graph


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="Snapshot JSON (default: the synthetic example)")
    args = parser.parse_args(argv)
    source = args.input or files("lotholdout").joinpath("data", "demo.json")
    try:
        snapshot = Snapshot.model_validate_json(source.read_bytes())
    except ValidationError as exc:
        first = exc.errors(include_input=False, include_url=False)[0]
        field = ".".join(map(str, first["loc"])) or "snapshot"
        parser.exit(2, f"Invalid input: {field}: {first['msg']}\n")
    except OSError as exc:
        parser.exit(2, f"Invalid input: {exc}\n")
    result = build_graph().invoke({"snapshot": snapshot})
    print(json.dumps(result["report"], indent=2, allow_nan=False))
