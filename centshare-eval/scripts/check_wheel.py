"""Run public commands against the installed distribution, outside the source tree."""

import json
import subprocess
import sys
from pathlib import Path

cli = Path(sys.executable).with_name("centshare")
reports = Path(sys.argv[1])


def run(*args: str, expected: int = 0) -> dict:
    proc = subprocess.run([cli, *args], check=False, capture_output=True, text=True, timeout=60)
    if proc.returncode != expected:
        raise SystemExit(f"Unexpected CLI exit {proc.returncode}: {proc.stderr}")
    return json.loads(proc.stdout)


bench = run("bench")
reference = Path(__file__).resolve().parents[1] / "docs" / "benchmark.json"
if bench != json.loads(reference.read_text()):
    raise SystemExit("Installed benchmark differs from the recorded report")
priced = run("quote", "--example", "floor")
if [row["cents"] for row in priced["plan"]["lines"]] != [100, 675, 225]:
    raise SystemExit("Installed allocator failed the capped example")
draft = Path("draft.json")
draft.write_text('{"header_cents":1000,"protected":[]}')
approved = run("audit", "--mode", "delegate", "--example", "floor", "--draft", str(draft))
if approved["verified_plan"] != priced["plan"]:
    raise SystemExit("Installed tool delegation disagrees with the reference")
draft.write_text('{"header_cents":0,"protected":[]}')
review = run("audit", "--mode", "delegate", "--example", "zero", "--draft", str(draft), expected=1)
if review["verified_plan"] is not None or review["intent_issue"] != "instruction_mismatch":
    raise SystemExit("An unconfirmed instruction passed")
for name, result in (
    ("benchmark", bench),
    ("capped", priced),
    ("verified", approved),
    ("review", review),
):
    (reports / f"{name}.json").write_text(json.dumps(result, indent=2) + "\n")
