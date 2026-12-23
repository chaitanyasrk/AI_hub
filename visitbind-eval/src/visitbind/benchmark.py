"""Score authored counterexamples separately from unmodified local model outputs."""

import json

from pydantic import TypeAdapter

from .ledger import Draft, Record, Session, resource
from .workflow import workflow


class Case(Record):
    id: str
    session: str
    should_pass: bool
    draft: Draft


def sessions() -> dict[str, Session]:
    return TypeAdapter(dict[str, Session]).validate_json(resource("sessions.json").read_bytes())


def cases() -> dict[str, Case]:
    suite = TypeAdapter(list[Case]).validate_json(resource("cases.json").read_bytes())
    return {c.id: c for c in suite}


def check(graph, session: Session, draft: str) -> dict:
    state = graph.invoke({"session": session, "candidate": draft})
    return {"audit": state["audit"].model_dump(mode="json"), "handoff": state["handoff"]}


def benchmark() -> dict:
    graph = workflow()
    sources = sessions()
    rows = []
    for c in cases().values():
        a = check(graph, sources[c.session], c.draft.model_dump_json())["audit"]
        rows.append(
            {
                "case": c.id,
                "should_pass": c.should_pass,
                "passed": a["decision"] == "pass",
                "token_f1": a["token_f1"],
                "fact_f1": a["fact_f1"],
                "evidence_f1": a["evidence_f1"],
            }
        )
    capture = json.loads(resource("model.json").read_bytes())
    observations = {
        name: check(graph, sources[name], raw) for name, raw in capture["outputs"].items()
    }
    return {
        "cases": rows,
        "correct_decisions": sum(r["should_pass"] == r["passed"] for r in rows),
        "wrong_drafts_with_perfect_token_f1": sum(
            not r["should_pass"] and r["token_f1"] == 1 for r in rows
        ),
        "model": capture["model"],
        "model_results": observations,
    }
