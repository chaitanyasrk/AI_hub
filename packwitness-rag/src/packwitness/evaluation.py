"""Score both the decision and the underlying acquisition IDs against authored labels."""

import json

from .models import MODES, Query, read_fixture


def benchmark(graph, k: int) -> dict:
    cases = json.loads(read_fixture("cases.json"))
    results = {}
    for mode in MODES:
        rows = []
        for case in cases:
            query = Query(**case["query"], k=k)
            report = graph.invoke({"query": query, "mode": mode})["report"]
            observed = (report["status"], report["value"])
            target = (case["status"], case["value"])
            actual = set(report["capture_ids"])
            wanted = set(case["captures"])
            rows.append(
                {
                    "case": case["id"],
                    "correct": observed == target,
                    "expected": target,
                    "actual": observed,
                    "false_corroboration": report["status"] == "corroborated"
                    and observed != target,
                    "matched_captures": len(actual & wanted),
                    "reference_captures": len(wanted),
                    "cited_captures": sorted(actual),
                    "examined_count": report["examined_count"],
                }
            )
        results[mode] = {
            "cases": len(rows),
            "correct": sum(r["correct"] for r in rows),
            "false_corroborations": sum(r["false_corroboration"] for r in rows),
            "capture_recall": sum(r["matched_captures"] for r in rows)
            / sum(r["reference_captures"] for r in rows),
            "mean_examined": sum(r["examined_count"] for r in rows) / len(rows),
            "details": rows,
        }
    return results
