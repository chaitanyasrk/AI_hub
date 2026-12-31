"""Compare two assignment policies on exactly the same scored offers."""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .models import Comparison, Plan, Shift
from .planner import Edges, explain_shortage, first_come, score_offers, whole_shift


class State(TypedDict, total=False):
    shift: Shift
    away: list[str]
    edges: Edges
    baseline: Plan
    best: Plan
    report: Comparison


def build_graph():
    def score(state: State) -> dict:
        return {"edges": score_offers.invoke({"shift": state["shift"], "away": state["away"]})}

    def sequential(state: State) -> dict:
        return {"baseline": first_come(state["edges"])}

    def joint(state: State) -> dict:
        return {"best": whole_shift(state["edges"])}

    def compare(state: State) -> dict:
        return {
            "report": Comparison(
                first_come=state["baseline"],
                whole_shift=state["best"],
                shortage=explain_shortage(state["edges"], state["best"]),
            )
        }

    graph = StateGraph(State)
    for node in (score, sequential, joint, compare):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "score")
    graph.add_edge("score", "sequential")
    graph.add_edge("score", "joint")
    graph.add_edge(["sequential", "joint"], "compare")
    graph.add_edge("compare", END)
    return graph.compile()
