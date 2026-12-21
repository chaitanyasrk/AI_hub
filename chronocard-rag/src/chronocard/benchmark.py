"""Score historical answers by exact edition, passage and abstention reason."""

from pydantic import TypeAdapter

from .ledger import Id, Ledger, Question, Record, Status, fixture
from .workflow import build_workflow


class Case(Record):
    id: Id
    request: Question
    status: Status
    edition: Id | None = None
    passage: Id | None = None


def benchmark(ledger: Ledger) -> dict:
    cases = TypeAdapter(tuple[Case, ...]).validate_json(fixture("cases.json"))
    results = {}
    for mode in ("publication_only", "event_only", "both_clocks"):
        graph = build_workflow(ledger, mode)
        errors = []
        future_editions = outside_period = 0
        for case in cases:
            query = case.request
            answer = graph.invoke({"request": query})["answer"]
            passage = answer.passage
            key = (answer.status, answer.edition, passage.id if passage else None)
            if key != (case.status, case.edition, case.passage):
                errors.append(case.id)
            if answer.published is not None and answer.published > query.as_of:
                future_editions += 1
            if passage is not None and not passage.covers(query.event):
                outside_period += 1
        results[mode] = {
            "exact": len(cases) - len(errors),
            "cases": len(cases),
            "future_editions": future_editions,
            "outside_period": outside_period,
            "failed_cases": errors,
        }
    return results
