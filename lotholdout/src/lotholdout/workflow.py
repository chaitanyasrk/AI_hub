"""Evaluate independent controls in parallel before computing paired score differences."""

from functools import partial
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .benchmark import Policy, evaluate_policy
from .schema import Snapshot


class State(TypedDict, total=False):
    snapshot: Snapshot
    as_of_cutoff: dict
    late_labels: dict
    sibling_frames: dict
    report: dict


POLICIES: tuple[Policy, ...] = ("as_of_cutoff", "late_labels", "sibling_frames")


def evaluate(state: State, *, policy: Policy) -> dict:
    return {policy: evaluate_policy.invoke({"snapshot": state["snapshot"], "policy": policy})}


def summarize(state: State) -> dict:
    scores = {policy: state[policy] for policy in POLICIES}
    n = scores["as_of_cutoff"]["evaluated_lots"]
    deltas = {
        "admit_late_labels": scores["late_labels"]["correct"] - scores["as_of_cutoff"]["correct"],
        "add_sibling_frames": scores["sibling_frames"]["correct"]
        - scores["late_labels"]["correct"],
    }
    return {
        "report": {
            "cutoff": state["snapshot"].cutoff.isoformat(),
            "evaluation_unit": "first frame of each new lot",
            "evaluated_lots": n,
            "policies": scores,
            "accuracy_change_pp": {
                name: round(100 * difference / n, 4) for name, difference in deltas.items()
            },
        }
    }


def build_graph():
    graph = StateGraph(State)
    for policy in POLICIES:
        graph.add_node(f"fit_{policy}", partial(evaluate, policy=policy))
        graph.add_edge(START, f"fit_{policy}")
    graph.add_node("compare", summarize)
    graph.add_edge([f"fit_{policy}" for policy in POLICIES], "compare")
    graph.add_edge("compare", END)
    return graph.compile()
