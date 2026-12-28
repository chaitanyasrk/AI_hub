"""Replay labeled proposals and captured local model output through the real graph."""

import json
from importlib.resources import files

from .pricing import scenarios
from .workflow import graph


def fixture(name: str):
    return json.loads(files("centshare").joinpath("data", name).read_bytes())


def benchmark() -> dict:
    runner = graph()
    examples = scenarios()
    counts = {
        k: {"correct": 0, "false_accepts": 0, "false_rejects": 0}
        for k in ("balanced", "within_bounds", "exact")
    }
    reviewed = []
    for record in fixture("proposals.json"):
        s = examples[record["scenario"]]
        report = runner.invoke({"scenario": s, "raw": record["raw"], "mode": "direct"})["output"]
        for name, tally in counts.items():
            passed = report["score"][name]
            if passed == record["expected_verified"]:
                tally["correct"] += 1
            elif passed:
                tally["false_accepts"] += 1
            else:
                tally["false_rejects"] += 1
        reviewed.append(
            {
                "case": record["case"],
                "expected_verified": record["expected_verified"],
                "verdict": report["score"],
            }
        )
    capture = fixture("model-runs.json")
    modes = {k: {"runs": 0, "verified": 0} for k in ("direct", "delegate")}
    observations = []
    for record in capture["results"]:
        mode = record["mode"]
        report = runner.invoke(
            {"scenario": examples[record["scenario"]], "raw": record["raw"], "mode": mode}
        )["output"]
        modes[mode]["runs"] += 1
        modes[mode]["verified"] += int(report["decision"] == "verified")
        observations.append(
            {
                "scenario": record["scenario"],
                "mode": mode,
                "decision": report["decision"],
                "intent_issue": report["intent_issue"],
                "issues": report["score"]["issues"],
            }
        )
    return {
        "labeled_proposals": len(reviewed),
        "checks": counts,
        "model": capture["model"],
        "modes": modes,
        "cases": reviewed,
        "model_observations": observations,
    }
