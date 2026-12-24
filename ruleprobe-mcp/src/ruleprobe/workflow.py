"""Expose the diagnostic step as a typed LangChain tool backed by LangGraph."""

from typing import TypedDict

from langchain_core.tools import tool
from langgraph.graph import END, START, StateGraph

from .planner import Plan, Planner, Request


class State(TypedDict, total=False):
    request: Request
    candidates: tuple[str, ...]
    plan: Plan


def build_tool(planner: Planner):
    def filter_evidence(state: State):
        request = state["request"]
        planner.validate(request)
        return {"candidates": planner.survivors(request.observations)}

    def choose(state: State):
        return {"plan": planner.plan(state["request"], state["candidates"])}

    graph = StateGraph(State)
    graph.add_node("filter_evidence", filter_evidence)
    graph.add_node("choose_experiment", choose)
    graph.add_edge(START, "filter_evidence")
    graph.add_edge("filter_evidence", "choose_experiment")
    graph.add_edge("choose_experiment", END)
    app = graph.compile()

    @tool
    def next_quote(request: Request) -> Plan:
        """Diagnose observed line totals and recommend an informative sandbox quote."""
        return app.invoke({"request": request})["plan"]

    return next_quote
