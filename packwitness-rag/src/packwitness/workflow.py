"""Build an extractive answer from documents, or from distinct source acquisitions."""

from collections import defaultdict
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .answers import answer, transcription_changes
from .models import Copy, Mode, Observation, Query
from .retrieval import Index, collect, retrieval_tool


class State(TypedDict, total=False):
    query: Query
    mode: Mode
    seeds: list[str]
    examined: list[str]
    missing: list[str]
    report: dict


def decide(groups: dict[str, set[str]], missing: list[str]) -> tuple[str, str | None]:
    if len(groups) > 1:
        return "conflict", None
    if missing:
        return "open_lineage", None
    if not groups:
        return "no_evidence", None
    value, votes = next(iter(groups.items()))
    return ("corroborated" if len(votes) >= 2 else "single_source"), value


def build_graph(index: Index):
    retrieve = retrieval_tool(index)

    def rank(state: State) -> dict:
        return {"seeds": retrieve.invoke({"query": state["query"]})}

    def expand(state: State) -> dict:
        examined, missing = collect(index, state["query"], state["seeds"], state["mode"])
        return {"examined": examined, "missing": missing}

    def assess(state: State) -> dict:
        groups = defaultdict(set)
        captures = set()
        citations = []
        for doc_id in state["examined"]:
            doc = index.entries[doc_id]
            if isinstance(doc, Observation):
                captures.add(doc.capture)
            if state["mode"] == "flat":
                groups[doc.value].add(doc_id)
            elif isinstance(doc, Observation):
                groups[doc.value].add(doc.capture)
            citations.append(
                {
                    "id": doc.id,
                    "value": doc.value,
                    "text": doc.text,
                    **(
                        {"parents": list(doc.parents)}
                        if isinstance(doc, Copy)
                        else {"capture": doc.capture}
                    ),
                }
            )
        status, value = decide(groups, state["missing"])
        query = state["query"]
        return {
            "report": {
                "lot": query.lot,
                "attribute": query.attribute,
                "mode": state["mode"],
                "status": status,
                "answer": answer(query, status, groups, state["missing"]),
                "changed_claims": None
                if state["mode"] == "flat"
                else transcription_changes(index, state["examined"]),
                "value": value,
                "retrieved": state["seeds"],
                "citations": citations,
                "votes": {v: sorted(ids) for v, ids in sorted(groups.items())},
                "capture_ids": sorted(captures),
                "unresolved_ids": state["missing"],
                "examined_count": len(citations),
            }
        }

    graph = StateGraph(State)
    for node in (rank, expand, assess):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "rank")
    graph.add_edge("rank", "expand")
    graph.add_edge("expand", "assess")
    graph.add_edge("assess", END)
    return graph.compile()
