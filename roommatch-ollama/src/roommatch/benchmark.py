from langchain_core.embeddings import Embeddings

from .domain import Ledger, Report, Suite
from .matching import lexical, semantic, workflow

LEXICAL_FLOOR = 0.30
SEMANTIC_FLOOR = 0.55


def evaluate(ledger: Ledger, suite: Suite, embeddings: Embeddings):
    suite.check(ledger)
    scores = {}
    for mode, scorer, threshold, scoped in (
        ("lexical_room", lexical, LEXICAL_FLOOR, True),
        ("semantic_all_rooms", semantic(embeddings), SEMANTIC_FLOOR, False),
        ("semantic_room", semantic(embeddings), SEMANTIC_FLOOR, True),
    ):
        graph = workflow(ledger, scorer, floor=threshold, scoped=scoped)
        rows = []
        for case in suite.root:
            query = Report(site=case.site, room=case.room, text=case.text)
            result = graph.invoke({"report": query})["result"]
            rows.append(
                {
                    "case": case.id,
                    "expected": case.expected,
                    "predicted": result["ticket"],
                    "status": result["status"],
                }
            )
        correct = sum(r["predicted"] == r["expected"] and r["expected"] is not None for r in rows)
        suggested = sum(r["predicted"] is not None for r in rows)
        duplicates = sum(r["expected"] is not None for r in rows)
        scores[mode] = {
            "correct_suggestions": correct,
            "wrong_suggestions": suggested - correct,
            "missed_duplicates": duplicates - correct,
            "correct_abstentions": sum(
                r["predicted"] is None and r["expected"] is None for r in rows
            ),
            "cases": rows,
        }
    return scores
