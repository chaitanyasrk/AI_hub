from pathlib import Path
from tempfile import TemporaryDirectory

from pydantic import TypeAdapter

from .domain import Case, Event, fixture
from .ledger import ingest
from .workflow import recall_tool, workflow


def benchmark() -> dict:
    cases = TypeAdapter(list[Case]).validate_json(fixture("cases.json"))
    with TemporaryDirectory() as directory:
        db = Path(directory) / "ledger.db"
        ingest(db, TypeAdapter(list[Event]).validate_json(fixture("events.json")))
        result = {}
        for mode, proposals in (("latest_mention", True), ("confirmed_memory", False)):
            graph = workflow(db, include_proposals=proposals)
            rows = []
            for case in cases:
                answer = recall_tool(graph, case.scope).invoke({"question": case.question})
                rows.append(
                    {
                        "case": case.id,
                        "correct": answer == case.expected.model_dump(),
                        "expected": case.expected.model_dump(),
                        "actual": answer,
                    }
                )
            result[mode] = {
                "exact": sum(row["correct"] for row in rows),
                "total": len(rows),
                "cases": rows,
            }
        return result
