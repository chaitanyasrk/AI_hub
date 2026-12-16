"""Bind trusted quote context when exposing the cross-thread memory tool."""

from pathlib import Path
from typing import TypedDict

from langchain.tools import tool
from langgraph.graph import END, START, StateGraph

from .domain import Answer, Question, Scope, Term
from .intent import term_index
from .ledger import recall


class Request(TypedDict):
    scope: Scope
    question: str


class State(Request, total=False):
    term: Term | None
    answer: Answer


def workflow(db: Path, *, include_proposals: bool = False):
    def identify(state: State):
        return {"term": term_index().identify(state["question"])}

    def lookup(state: State):
        return {
            "answer": recall(db, state["scope"], state["term"], include_proposals=include_proposals)
        }

    def clarify(state: State):
        return {"answer": Answer(status="clarify")}

    graph = StateGraph(State, input_schema=Request)
    graph.add_node("identify", identify)
    graph.add_node("lookup", lookup)
    graph.add_node("clarify", clarify)
    graph.add_edge(START, "identify")
    graph.add_conditional_edges(
        "identify", lambda state: "lookup" if state["term"] else "clarify", ["lookup", "clarify"]
    )
    graph.add_edge("lookup", END)
    graph.add_edge("clarify", END)
    return graph.compile()


def recall_tool(graph, scope: Scope):
    @tool
    def recall_quote_term(question: Question) -> dict:
        """Recall a confirmed unit price, discount or quantity for the selected quote line and revision."""
        answer = graph.invoke({"scope": scope, "question": question})["answer"]
        return answer.model_dump()

    return recall_quote_term
