"""Audit a direct model draft or delegate arithmetic to a LangChain pricing tool."""

from typing import TypedDict

from langchain.tools import tool
from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from .generate import Mode
from .pricing import Calculation, Intent, Quote, Scenario, allocate
from .scoring import CentAllocationMetric, LLMTestCase, Order


@tool
def spread_discount(quote: Quote, intent: Intent) -> dict:
    """Calculate exact line discounts in cents for a protected-line instruction."""
    return allocate(quote, intent).model_dump(mode="json")


class State(TypedDict, total=False):
    scenario: Scenario
    raw: str
    mode: Mode
    reference: Calculation
    candidate: str
    intent_issue: str | None
    output: dict


def reference(state: State):
    scenario = state["scenario"]
    return {"reference": allocate(scenario.quote, scenario.confirmed)}


def direct(state: State):
    return {"candidate": state["raw"], "intent_issue": None}


def delegate(state: State):
    scenario = state["scenario"]
    try:
        intent = Intent.model_validate_json(state["raw"])
        result = Calculation.model_validate(
            spread_discount.invoke({"quote": scenario.quote, "intent": intent})
        )
    except (ValidationError, ValueError):
        return {"candidate": "", "intent_issue": "invalid_instruction"}
    matches = intent.header_cents == scenario.confirmed.header_cents and set(
        intent.protected
    ) == set(scenario.confirmed.protected)
    return {
        "candidate": result.plan.model_dump_json(),
        "intent_issue": None if matches else "instruction_mismatch",
    }


def score(state: State):
    scenario = state["scenario"]
    calc = state["reference"]
    metric = CentAllocationMetric()
    metric.measure(
        LLMTestCase(
            input=Order(quote=scenario.quote, intent=scenario.confirmed).model_dump_json(),
            actual_output=state["candidate"],
            expected_output=calc.plan.model_dump_json(),
        )
    )
    ok = metric.is_successful() and state["intent_issue"] is None
    return {
        "output": {
            "scenario": scenario.name,
            "mode": state["mode"],
            "decision": "verified" if ok else "review",
            "intent_issue": state["intent_issue"],
            "score": metric.verdict.model_dump(mode="json"),
            "reference": calc.model_dump(mode="json"),
            "verified_plan": calc.plan.model_dump(mode="json") if ok else None,
        }
    }


def graph():
    builder = StateGraph(State)
    builder.add_node("calculate_reference", reference)
    builder.add_node("direct", direct)
    builder.add_node("delegate", delegate)
    builder.add_node("score", score)
    builder.add_edge(START, "calculate_reference")
    builder.add_conditional_edges(
        "calculate_reference", lambda state: state["mode"], ["direct", "delegate"]
    )
    builder.add_edge("direct", "score")
    builder.add_edge("delegate", "score")
    builder.add_edge("score", END)
    return builder.compile()
