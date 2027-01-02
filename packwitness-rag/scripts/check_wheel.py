"""Run the installed benchmark and check the main evidence trail outside the checkout."""

import json
import subprocess
import sys
from pathlib import Path


def run(*args: str) -> dict:
    cmd = [str(Path(sys.executable).with_name("packwitness")), *args]
    result = subprocess.run(cmd, check=True, text=True, capture_output=True, timeout=90)
    return json.loads(result.stdout)


def main(reports: Path) -> None:
    bench = run("bench")
    if [bench[m]["correct"] for m in ("flat", "trace", "register")] != [9, 20, 23]:
        raise ValueError("Installed benchmark disagrees with the labeled fixture")
    example = run(
        "ask", "PK17", "corner", "Which corner sleeve does the pallet closeout handoff record?"
    )
    if example["status"] != "conflict" or example["capture_ids"] != ["CAM-17", "DOCK-17"]:
        raise ValueError("Installed CLI lost a primary source")
    for name, obj in (("benchmark", bench), ("example", example)):
        (reports / f"{name}.json").write_text(json.dumps(obj, indent=2) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
