"""Route a quote through validation, optimization and independent rule checks."""

from time import monotonic
from typing import TypedDict

from langchain_core.tools import tool
from langgraph.graph import END, START, StateGraph

from . import solver
from .catalog import Catalog, Objective, Plan, Proposal, Quote, SkuList, violations


class State(TypedDict, total=False):
    quote: Quote
    initial_violations: tuple[str, ...]
    before_cents: int
    plan: Plan


def build_tool(catalog: Catalog):
    prices = catalog.prices

    def inspect(state: State):
        quote = state["quote"]
        unknown = (set(quote.selected) | set(quote.frozen)).difference(prices)
        if unknown:
            raise ValueError(f"unknown SKU: {', '.join(sorted(unknown))}")
        return {
            "initial_violations": violations(catalog.rules, set(quote.selected)),
            "before_cents": sum(prices[s] for s in quote.selected),
        }

    def route(state: State):
        if not state["initial_violations"] and state["quote"].objective == "fewest_edits":
            return "keep"
        return "optimize"

    def assemble(state: State, after: set[str] | None, *, conflict=None):
        quote = state["quote"]
        before = set(quote.selected)
        proposal = None
        if after is None:
            status = "blocked" if conflict is not None else "review"
        else:
            changed = before ^ after
            if violations(catalog.rules, after) or changed.intersection(quote.frozen):
                raise RuntimeError("solver result failed the independent feasibility check")
            proposal = Proposal(
                selected=tuple(sorted(after)),
                added=tuple(sorted(after - before)),
                removed=tuple(sorted(before - after)),
                total_cents=sum(prices[s] for s in after),
            )
            status = "repair" if changed else "unchanged"
        return {
            "plan": Plan(
                status=status,
                objective=quote.objective,
                before_cents=state["before_cents"],
                initial_violations=state["initial_violations"],
                proposal=proposal,
                conflict=conflict,
            )
        }

    def optimize(state: State):
        quote = state["quote"]
        deadline = monotonic() + 5
        try:
            after = solver.solve(
                catalog, quote, catalog.rules, quote.frozen, optimize=True, deadline=deadline
            )
            conflict = (
                None if after is not None else solver.irreducible_conflict(catalog, quote, deadline)
            )
        except solver.Unproven:
            return assemble(state, None)
        return assemble(state, after, conflict=conflict)

    graph = StateGraph(State)
    graph.add_node("inspect", inspect)
    graph.add_node("keep", lambda state: assemble(state, set(state["quote"].selected)))
    graph.add_node("optimize", optimize)
    graph.add_edge(START, "inspect")
    graph.add_conditional_edges("inspect", route, ["keep", "optimize"])
    graph.add_edge("keep", END)
    graph.add_edge("optimize", END)
    app = graph.compile()

    @tool(args_schema=Quote)
    def plan_bundle(
        selected: SkuList, frozen: SkuList = (), objective: Objective = "fewest_edits"
    ) -> Plan:
        """Find an optimal bundle repair while preserving every frozen SKU's membership."""
        quote = Quote(selected=selected, frozen=frozen, objective=objective)
        return app.invoke({"quote": quote})["plan"]

    return plan_bundle
