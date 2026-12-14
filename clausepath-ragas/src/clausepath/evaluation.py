from statistics import mean

from .catalog import Catalog, Suite
from .retrieval import MODES, build_graph


def run_benchmark(book: Catalog, suite: Suite, limit: int) -> dict:
    suite.check(book)
    graph = build_graph(book)
    report = {}
    for mode in MODES:
        rows = []
        for case in suite.cases:
            ids = graph.invoke({"mode": mode, "question": case.question, "limit": limit})["ids"]
            gold = set(case.reference)
            hits = gold.intersection(ids)
            rows.append(
                {
                    "case": case.id,
                    "user_input": case.question,
                    "retrieved_context_ids": ids,
                    "reference_context_ids": list(case.reference),
                    "precision": len(hits) / len(ids) if ids else None,
                    "recall": len(hits) / len(gold) if gold else None,
                    "exact": set(ids) == gold,
                }
            )
        positive = [row for row in rows if row["reference_context_ids"]]
        negative = [row for row in rows if not row["reference_context_ids"]]
        report[mode] = {
            "precision": mean(row["precision"] or 0.0 for row in positive),
            "recall": mean(row["recall"] for row in positive),
            "mean_cards": mean(len(row["retrieved_context_ids"]) for row in positive),
            "exact_answerable": sum(row["exact"] for row in positive),
            "answerable": len(positive),
            "correct_abstentions": sum(row["exact"] for row in negative),
            "unanswerable": len(negative),
            "cases": rows,
        }
    return {"limit": limit, "modes": report}
