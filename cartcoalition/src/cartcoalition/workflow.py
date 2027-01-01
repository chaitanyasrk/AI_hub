"""Estimate missing prices and derive evidence bounds on independent LangGraph branches."""

from fractions import Fraction
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .attribution import attribute, envelope
from .models import Book, Effect, Receipt, Replay
from .surrogate import estimate_prices


class State(TypedDict, total=False):
    book: Book
    values: list[int]
    bounds: list[tuple[Fraction, Fraction]]
    replay: Replay | None
    report: dict


def direction(low: Fraction, high: Fraction) -> str:
    if low > 0:
        return "increase"
    if high < 0:
        return "decrease"
    if low == high:
        return "unchanged"
    return "uncertain"


def build_graph():
    def predict(state: State) -> dict:
        return {"values": estimate_prices.invoke({"book": state["book"]})}

    def bound(state: State) -> dict:
        limits, replay = envelope(state["book"])
        return {"bounds": limits, "replay": replay}

    def explain(state: State) -> dict:
        book = state["book"]
        table = book.table()
        values = state["values"]
        estimates = attribute(values, len(book.factors))
        effects = []
        for i, name in enumerate(book.factors):
            singleton = table[1 << i]
            low, high = state["bounds"][i]
            effects.append(
                Effect(
                    factor=name,
                    lower_cents=low,
                    ridge_estimate_cents=estimates[i],
                    midpoint_cents=(low + high) / 2,
                    direction=direction(low, high),
                    upper_cents=high,
                    standalone_cents=singleton.net_cents - values[0]
                    if isinstance(singleton, Receipt)
                    else None,
                )
            )
        replay = state["replay"]
        return {
            "report": {
                "net_change_cents": values[-1] - values[0],
                "status": "bounded" if replay else "identified",
                "effects": [e.model_dump(mode="json") for e in effects],
                "next_replay": replay.model_dump(mode="json") if replay else None,
                "scenarios": [
                    {
                        **table[mask].model_dump(mode="json"),
                        "used_cents": value,
                        "source": "receipt"
                        if isinstance(table[mask], Receipt)
                        else "bounded_estimate",
                    }
                    for mask, value in enumerate(values)
                ],
            }
        }

    graph = StateGraph(State)
    for node in (predict, bound, explain):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "predict")
    graph.add_edge(START, "bound")
    graph.add_edge(["predict", "bound"], "explain")
    graph.add_edge("explain", END)
    return graph.compile()
