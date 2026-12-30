"""Score routing decisions against independently labeled questions and source cells."""

import json
from importlib.resources import files

from .search import FIELDS


def cases() -> list[dict]:
    return json.loads(files("cellledger").joinpath("data", "cases.json").read_text())


def evaluate(graph, labeled: list[dict]) -> dict:
    report = {}
    for view in FIELDS:
        details = []
        for case in labeled:
            answer = graph.invoke({"question": case["question"], "view": view})["result"]
            observed = (
                answer["status"],
                answer.get("desk"),
                answer.get("evidence", {}).get("cell"),
            )
            expected = (case["status"], case.get("desk"), case.get("cell"))
            details.append(
                {
                    "id": case["id"],
                    "correct": observed == expected,
                    "wrong_route": answer["status"] == "routed" and observed != expected,
                    "expected": expected,
                    "observed": observed,
                }
            )
        report[view] = {
            "correct": sum(item["correct"] for item in details),
            "wrong_routes": sum(item["wrong_route"] for item in details),
            "total": len(labeled),
            "cases": details,
        }
    return report
