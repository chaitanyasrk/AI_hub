"""Enumerate all absence combinations on the bundled five-guide shift."""

from itertools import combinations

from .models import load_shift
from .workflow import build_graph


def benchmark() -> dict:
    shift = load_shift()
    graph = build_graph()
    guides = sorted(guide.id for guide in shift.guides)
    scenarios = []
    for count in range(len(guides) + 1):
        for away in combinations(guides, count):
            result = graph.invoke({"shift": shift, "away": list(away)})["report"]
            scenarios.append(
                {
                    "away": list(away),
                    "first_come": result.first_come.covered,
                    "whole_shift": result.whole_shift.covered,
                    "unavoidable_waits": len(result.whole_shift.waiting),
                }
            )
    return {
        "scenarios": scenarios,
        "count": len(scenarios),
        "total_requests": len(scenarios) * len(shift.requests),
        "first_come_covered": sum(s["first_come"] for s in scenarios),
        "whole_shift_covered": sum(s["whole_shift"] for s in scenarios),
        "improved_scenarios": sum(s["whole_shift"] > s["first_come"] for s in scenarios),
    }
