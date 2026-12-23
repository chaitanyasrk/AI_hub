"""Use one receipt replay and an independent DeepEval metric per handoff."""

from typing import TypedDict

from langchain_core.tools import tool
from langgraph.graph import END, START, StateGraph

from .ledger import Draft, Session, replay, transcript
from .scoring import Audit, LLMTestCase, VisitEvidenceMetric


class State(TypedDict, total=False):
    session: Session
    candidate: str
    reference: Draft
    audit: Audit
    handoff: str | None


@tool
def appointment_reference(session: Session) -> Draft:
    """Replay booking receipts and return the current facts with their source event IDs."""
    return replay(session)


def workflow():
    def reconstruct(state: State):
        return {
            "reference": appointment_reference.invoke({"session": state["session"].model_dump()})
        }

    def evaluate(state: State):
        metric = VisitEvidenceMetric()
        metric.measure(
            LLMTestCase(
                input=transcript(state["session"]),
                actual_output=state["candidate"],
                expected_output=state["reference"].model_dump_json(),
            )
        )
        return {"audit": metric.report}

    def release(state: State):
        lines = []
        for fact in state["reference"].facts:
            time = f" {fact.slot}" if fact.slot is not None else ""
            lines.append(f"{fact.visit} {fact.status}{time} [{fact.source}]")
        return {"handoff": "\n".join(lines)}

    graph = StateGraph(State)
    graph.add_node("reconstruct", reconstruct)
    graph.add_node("evaluate", evaluate)
    graph.add_node("release", release)
    graph.add_node("review", lambda _: {"handoff": None})
    graph.add_edge(START, "reconstruct")
    graph.add_edge("reconstruct", "evaluate")
    graph.add_conditional_edges(
        "evaluate",
        lambda s: "release" if s["audit"].decision == "pass" else "review",
        ["release", "review"],
    )
    graph.add_edge("release", END)
    graph.add_edge("review", END)
    return graph.compile()
