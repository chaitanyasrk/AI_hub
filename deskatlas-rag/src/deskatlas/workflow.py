"""Scope, rank, then expand a single supported match into its full section."""

from datetime import date
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .handbook import Handbook
from .search import ParagraphRetriever


class Result(TypedDict):
    status: str
    source: str | None
    title: str | None
    matched_paragraph: int | None
    evidence: list[str]


class Request(TypedDict):
    campus: str
    as_of: date
    question: str


class State(Request, total=False):
    source: str
    number: int
    result: Result


def build_workflow(book: Handbook):
    by_source = {section.source: section for section in book.sections}

    def retrieve(state: State):
        active = book.active(state["campus"], state["as_of"])
        documents = [d for section in active.values() for d in section.children()]
        hits = ParagraphRetriever(documents=documents).invoke(state["question"])
        best = {}
        for hit in hits:
            best.setdefault(hit.metadata["source"], hit.metadata)
        contenders = list(best.values())
        if not contenders or contenders[0]["score"] < 0.16:
            status = "no_evidence"
        elif len(contenders) > 1 and contenders[0]["score"] - contenders[1]["score"] < 0.04:
            status = "ambiguous"
        else:
            return {"source": contenders[0]["source"], "number": contenders[0]["paragraph"]}
        return {
            "result": Result(
                status=status, source=None, title=None, matched_paragraph=None, evidence=[]
            )
        }

    def expand(state: State):
        section = by_source[state["source"]]
        return {
            "result": Result(
                status="found",
                source=section.source,
                title=section.title,
                matched_paragraph=state["number"],
                evidence=list(section.paragraphs),
            )
        }

    graph = StateGraph(State, input_schema=Request)
    graph.add_node("retrieve", retrieve)
    graph.add_node("expand", expand)
    graph.add_edge(START, "retrieve")
    graph.add_conditional_edges(
        "retrieve", lambda state: END if "result" in state else "expand", [END, "expand"]
    )
    graph.add_edge("expand", END)
    return graph.compile()
