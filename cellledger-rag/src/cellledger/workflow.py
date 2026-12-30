"""Resolve request labels, retrieve cells, and render only an unambiguous destination."""

from typing import TypedDict

from langchain_core.documents import Document
from langgraph.graph import END, START, StateGraph

from .search import LabelIndex, View, lookup_tool, tokens
from .sheet import Sheet


class State(TypedDict, total=False):
    question: str
    view: View
    matches: dict[str, list[str]]
    cells: list[Document]
    result: dict


def build_graph(sheet: Sheet):
    indexes = {axis: LabelIndex(vocab) for axis, vocab in sheet.vocabulary.items()}
    lookup = lookup_tool(sheet)

    def resolve(state: State) -> dict:
        question = state["question"]
        if len(question) > 400:
            raise ValueError("Question exceeds 400 characters")
        words = tokens(question)
        return {"matches": {axis: index.match(words) for axis, index in indexes.items()}}

    def next_step(state: State) -> str:
        return (
            "retrieve"
            if all(len(values) == 1 for values in state["matches"].values())
            else "clarify"
        )

    def clarify(state: State) -> dict:
        return {
            "result": {
                "status": "clarify",
                "fields": {
                    axis: labels for axis, labels in state["matches"].items() if len(labels) != 1
                },
            }
        }

    def retrieve(state: State) -> dict:
        picked = {axis: labels[0] for axis, labels in state["matches"].items()}
        return {"cells": lookup.invoke({**picked, "view": state["view"]})}

    def render(state: State) -> dict:
        cells = state["cells"]
        if not cells:
            return {"result": {"status": "unlisted"}}
        if len(cells) > 1:
            return {
                "result": {"status": "ambiguous", "cells": [doc.metadata["cell"] for doc in cells]}
            }
        doc = cells[0]
        evidence = {
            "sheet": sheet.title,
            "cell": doc.metadata["cell"],
            "headers": doc.metadata["headers"],
        }
        if not doc.page_content:
            return {"result": {"status": "unpublished", "evidence": evidence}}
        return {"result": {"status": "routed", "desk": doc.page_content, "evidence": evidence}}

    graph = StateGraph(State)
    for node in (resolve, clarify, retrieve, render):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "resolve")
    graph.add_conditional_edges("resolve", next_step, ["clarify", "retrieve"])
    graph.add_edge("retrieve", "render")
    graph.add_edge("render", END)
    graph.add_edge("clarify", END)
    return graph.compile()
