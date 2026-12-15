"""Rank suggestions. The graph never changes a service ticket."""

import math
import re
from collections.abc import Callable
from typing import TypedDict

from langchain_core.embeddings import Embeddings
from langgraph.graph import END, START, StateGraph

from .domain import Ledger, Report, Ticket

Scorer = Callable[[str, list[Ticket]], list[float]]
MIN_GAP = 0.06


def lexical(text: str, tickets: list[Ticket]) -> list[float]:
    words = set(re.findall(r"[a-z0-9]+", text.casefold()))
    scores = []
    for ticket in tickets:
        other = set(re.findall(r"[a-z0-9]+", ticket.text.casefold()))
        scores.append(len(words & other) / max(1, len(words | other)))
    return scores


def cosine(left: list[float], right: list[float]) -> float:
    if len(left) != len(right) or not left:
        raise ValueError("Inconsistent embedding dimensions")
    magnitudes = math.hypot(*left) * math.hypot(*right)
    if not math.isfinite(magnitudes) or magnitudes == 0:
        raise ValueError("Embedding has invalid norm")
    return sum(a * b for a, b in zip(left, right, strict=True)) / magnitudes


def semantic(embeddings: Embeddings) -> Scorer:
    def score(text: str, tickets: list[Ticket]) -> list[float]:
        vectors = embeddings.embed_documents([text, *(t.text for t in tickets)])
        if len(vectors) != 1 + len(tickets):
            raise ValueError("Embedding count differs from input count")
        return [cosine(vectors[0], v) for v in vectors[1:]]

    return score


class State(TypedDict, total=False):
    report: Report
    pool: list[Ticket]
    result: dict


def workflow(ledger: Ledger, scorer: Scorer, *, floor: float, scoped: bool = True):
    def shortlist(state: State):
        report = state["report"]
        return {
            "pool": [
                t
                for t in ledger.root
                if t.status == "open" and (not scoped or t.location == report.location)
            ]
        }

    def empty(state: State):
        return {"result": {"status": "no_open_candidates", "ticket": None, "ranked": []}}

    def rank(state: State):
        pool = state["pool"]
        scores = scorer(state["report"].text, pool)
        ranked = sorted(zip(pool, scores, strict=True), key=lambda pair: (-pair[1], pair[0].id))
        best, top = ranked[0]
        if top < floor:
            status = "low_similarity"
        elif len(ranked) > 1 and top - ranked[1][1] < MIN_GAP:
            status = "ambiguous"
        else:
            status = "suggest"
        return {
            "result": {
                "status": status,
                "ticket": best.id if status == "suggest" else None,
                "ranked": [{"id": t.id, "score": round(s, 5)} for t, s in ranked],
            }
        }

    graph = StateGraph(State)
    graph.add_node("shortlist", shortlist)
    graph.add_node("empty", empty)
    graph.add_node("rank", rank)
    graph.add_edge(START, "shortlist")
    graph.add_conditional_edges(
        "shortlist", lambda state: "rank" if state["pool"] else "empty", ["rank", "empty"]
    )
    graph.add_edge("empty", END)
    graph.add_edge("rank", END)
    return graph.compile()
