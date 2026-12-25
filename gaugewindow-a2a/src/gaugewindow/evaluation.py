"""Compare feasibility decisions with hand-labeled shift requests."""

import json
from importlib.resources import files

from .calendar import Request
from .planner import slot


def cases() -> list[dict]:
    return json.loads(files("gaugewindow").joinpath("data", "cases.json").read_bytes())


async def benchmark(graph) -> dict:
    methods = ("both_have_offers", "first_offers_only", "join_all_pairs")
    scores = {
        method: {"correct": 0, "false_available": 0, "missed_window": 0} for method in methods
    }
    rows = []
    for case in cases():
        request = Request.model_validate(case["request"])
        state = await graph.ainvoke({"request": request})
        lines, gauges = state["line"].offers, state["gauge"].offers
        independent = bool(lines and gauges)
        # A common greedy shortcut takes the first qualified offer on each calendar.
        # Use earliest start and stable ID, independently of file ordering.
        first = None
        if independent:
            line, gauge = (min(offers, key=lambda o: (o.start, o.id)) for offers in (lines, gauges))
            first = slot(request, line, gauge)
        result = state["result"]["slot"]
        decisions = dict(
            zip(methods, (independent, first is not None, result is not None), strict=True)
        )
        expected = case["expected"] is not None
        for name, decision in decisions.items():
            if decision == expected:
                scores[name]["correct"] += 1
            elif decision:
                scores[name]["false_available"] += 1
            else:
                scores[name]["missed_window"] += 1
        rows.append(
            {
                "case": case["name"],
                "expected": case["expected"],
                "actual": result,
                "decisions": decisions,
            }
        )
    return {
        "cases": len(rows),
        "exact_slot_matches": sum(row["expected"] == row["actual"] for row in rows),
        "methods": scores,
        "results": rows,
    }
