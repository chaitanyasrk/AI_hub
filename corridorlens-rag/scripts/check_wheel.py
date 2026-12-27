"""Exercise the installed wheel in a clean environment outside the repository."""

import json
import subprocess
import sys
from pathlib import Path

cli = Path(sys.executable).with_name("corridorlens")
reports = Path(sys.argv[1])


def run(*args):
    proc = subprocess.run([cli, *args], check=True, capture_output=True, text=True, timeout=45)
    return json.loads(proc.stdout)


benchmark = run("bench")
reference = Path(__file__).resolve().parents[1] / "docs" / "benchmark.json"
if benchmark != json.loads(reference.read_text()):
    raise SystemExit("Installed benchmark differs from the published observations")

request = ("ask", "--from", "frnt doors", "--to", "paperwork collection", "--step-free")
detour = run(*request, "--depart", "09:56")
waiting = run(*request, "--depart", "10:15")
ambiguous = run("ask", "--from", "visitor desk", "--to", "CAFE", "--depart", "09:55")
if detour["arrival"] != "10:07" or [leg["notice"] for leg in detour["legs"]] != [
    "N04",
    "N05",
    "N03",
]:
    raise SystemExit("Installed graph failed to retrieve the supported detour")
if waiting["arrival"] != "10:25" or waiting["legs"][1]["wait_minutes"] != 3:
    raise SystemExit("Installed graph failed to wait for the lift")
if ambiguous["status"] != "needs_place" or set(ambiguous["origin"]["candidates"]) != {
    "INFO",
    "RECORDS",
}:
    raise SystemExit("Installed place resolver failed to identify ambiguity")
for name, output in (
    ("benchmark", benchmark),
    ("detour", detour),
    ("wait", waiting),
    ("clarify", ambiguous),
):
    (reports / f"{name}.json").write_text(json.dumps(output, indent=2) + "\n")
