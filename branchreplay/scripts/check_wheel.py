"""Run installed entry points outside the checkout and keep their evidence."""

import json
import subprocess
import sys
from pathlib import Path

cli = Path(sys.executable).with_name("branchreplay")
reports = Path(sys.argv[1])
for name, args in (
    ("benchmark", ["bench"]),
    ("withdrawal", ["demo", "--message", "leafprint slip"]),
    ("noop", ["demo", "--withdraw"]),
):
    result = subprocess.run([cli, *args], check=True, capture_output=True, text=True, timeout=60)
    (reports / f"{name}.json").write_text(result.stdout)
bench = json.loads((reports / "benchmark.json").read_text())
demo = json.loads((reports / "withdrawal.json").read_text())
noop = json.loads((reports / "noop.json").read_text())
if len(bench) != 6 or not all(
    report["all_checkpoints_equal_to_full"]["selective"] for report in bench.values()
):
    raise SystemExit("Installed replay diverged from the reference")
if demo != bench["mislabeled-batch"] or demo["gradient_updates"] != {
    "stale": 0,
    "selective": 24,
    "full": 144,
}:
    raise SystemExit("Installed repair did not reproduce the benchmark")
if (
    demo["route"]["stale"]["queue"] != "CARDS"
    or demo["route"]["selective"]["queue"] != "STATEMENTS"
):
    raise SystemExit("Installed router returned the wrong queues")
if noop != bench["no-op"]:
    raise SystemExit("No-op disagrees with the unmodified baseline")
invalid = subprocess.run(
    [cli, "demo", "--withdraw", "UNKNOWN"], check=False, capture_output=True, timeout=60
)
if invalid.returncode != 2 or invalid.stdout:
    raise SystemExit("Invalid ID must fail without a report")
