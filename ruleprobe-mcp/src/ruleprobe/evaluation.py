"""Replay the planner against separately calculated synthetic sandbox receipts."""

import csv
from importlib.resources import files
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .planner import Plan, Receipt, Request


def load_receipts() -> dict[str, dict[str, int]]:
    resource = files("ruleprobe").joinpath("data", "sandbox-receipts.csv")
    with resource.open("r", encoding="utf-8", newline="") as handle:
        rows = {}
        for row in csv.DictReader(handle):
            name = row.pop("profile")
            rows[name] = {probe: int(cents) for probe, cents in row.items()}
        return rows


class ReplayState(TypedDict, total=False):
    request: Request
    recorded: dict[str, int]
    plan: Plan


def build_replay(step):
    def diagnose(state: ReplayState):
        return {"plan": step.invoke({"request": state["request"].model_dump()})}

    def observe(state: ReplayState):
        request = state["request"]
        probe = state["plan"].next_quote.quote.id
        observed = Receipt(probe=probe, net_cents=state["recorded"][probe])
        return {
            "request": request.model_copy(
                update={
                    "observations": (*request.observations, observed),
                    "remaining": request.remaining - 1,
                }
            )
        }

    graph = StateGraph(ReplayState)
    graph.add_node("diagnose", diagnose)
    graph.add_node("observe", observe)
    graph.add_edge(START, "diagnose")
    graph.add_conditional_edges(
        "diagnose",
        lambda s: "observe" if s["plan"].status == "test_next" else END,
        ["observe", END],
    )
    graph.add_edge("observe", "diagnose")
    return graph.compile()


def benchmark(simulator) -> dict:
    worlds = load_receipts()
    results = {}
    for policy in ("fixed", "greedy", "lookahead"):
        runs = []
        for name, recorded in worlds.items():
            state = simulator.invoke({"request": Request(policy=policy), "recorded": recorded})
            plan = state["plan"]
            path = [r.probe for r in state["request"].observations]
            runs.append({"profile": name, "path": path, "correct": plan.candidates == (name,)})
        lengths = [len(r["path"]) for r in runs]
        results[policy] = {
            "identified": sum(r["correct"] for r in runs),
            "total_quotes": sum(lengths),
            "mean_quotes": sum(lengths) / len(lengths),
            "worst_quotes": max(lengths),
            "runs": runs,
        }
    return {"policies": results}
