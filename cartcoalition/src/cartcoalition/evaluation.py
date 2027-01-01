"""Mask published receipts and score price completion and one-replay policies."""

import json
from fractions import Fraction
from itertools import combinations

from .attribution import attribute
from .models import Book, Missing, load_book, read_fixture
from .workflow import build_graph


def evaluate() -> dict:
    truth = load_book(complete=True)
    table = truth.table()
    n = len(truth.factors)
    exact = attribute([table[i].net_cents for i in range(len(table))], n)
    limits = {
        truth.mask(s.active): s
        for s in (Missing.model_validate(x) for x in json.loads(read_fixture("bounds.json")))
    }
    graph = build_graph()
    records = []

    def replay(hidden):
        book = Book(
            factors=truth.factors,
            scenarios=tuple(limits[i] if i in hidden else s for i, s in sorted(table.items())),
        )
        return graph.invoke({"book": book})["report"]

    def width(report):
        return sum(
            Fraction(e["upper_cents"]) - Fraction(e["lower_cents"]) for e in report["effects"]
        )

    for count in (1, 2, 3):
        for hidden in combinations(sorted(limits), count):
            report = replay(hidden)
            best = truth.mask(tuple(report["next_replay"]["active"]))
            midpoint = attribute(
                [
                    Fraction(limits[i].lower_cents + limits[i].upper_cents, 2)
                    if i in hidden
                    else table[i].net_cents
                    for i in range(len(table))
                ],
                n,
            )
            ridge = [Fraction(e["ridge_estimate_cents"]) for e in report["effects"]]
            records.append(
                {
                    "hidden": [list(table[i].active) for i in hidden],
                    "suggested": list(table[best].active),
                    "contains_truth": all(
                        Fraction(e["lower_cents"]) <= actual <= Fraction(e["upper_cents"])
                        for e, actual in zip(report["effects"], exact, strict=True)
                    ),
                    "ridge_error": sum(abs(x - y) for x, y in zip(ridge, exact, strict=True)),
                    "midpoint_error": sum(abs(x - y) for x, y in zip(midpoint, exact, strict=True)),
                    "fixed_width": width(replay(set(hidden) - {hidden[0]})),
                    "adaptive_width": width(replay(set(hidden) - {best})),
                }
            )

    def avg(field, divisor):
        return round(float(sum(row[field] for row in records) / divisor), 2)

    return {
        "cases": len(records),
        "factor_checks": len(records) * n,
        "cases_covering_truth": sum(row["contains_truth"] for row in records),
        "mean_factor_error_cents": {
            "ridge": avg("ridge_error", len(records) * n),
            "midpoint": avg("midpoint_error", len(records) * n),
        },
        "mean_total_width_after_one_replay_cents": {
            "fixed": avg("fixed_width", len(records)),
            "adaptive": avg("adaptive_width", len(records)),
        },
        "strictly_narrower_cases": sum(
            row["adaptive_width"] < row["fixed_width"] for row in records
        ),
        "records": [
            {k: str(v) if isinstance(v, Fraction) else v for k, v in row.items()} for row in records
        ],
    }
