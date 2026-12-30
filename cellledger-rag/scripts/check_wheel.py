"""Exercise both installed console commands with the working directory outside the checkout."""

import json
import subprocess
import sys
from pathlib import Path


def run(cli: Path, *args: str) -> dict:
    data = subprocess.run([str(cli), *args], check=True, capture_output=True, text=True, timeout=90)
    return json.loads(data.stdout)


def main() -> None:
    reports = Path(sys.argv[1])
    cli = Path(sys.executable).with_name("cellledger")
    answer = run(cli, "ask", "Lakeview Central wants a check image in person")
    if (answer["desk"], answer["evidence"]["cell"]) != ("Cedar desk", "E5"):
        raise ValueError("Installed lookup disagrees with the source worksheet")
    benchmark = run(cli, "bench")
    if (benchmark["both"]["correct"], benchmark["leaves"]["correct"]) != (32, 8):
        raise ValueError("Installed benchmark does not reproduce the labeled results")
    (reports / "example.json").write_text(json.dumps(answer, indent=2) + "\n")
    (reports / "benchmark.json").write_text(json.dumps(benchmark, indent=2) + "\n")


if __name__ == "__main__":
    main()
