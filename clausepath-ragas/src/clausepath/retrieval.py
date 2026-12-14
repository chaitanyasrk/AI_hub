"""Compare flat retrieval and one-hop policy graph expansion."""

import math
import re
from collections import defaultdict
from functools import cached_property
from typing import Literal, TypedDict

from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from langgraph.graph import END, START, StateGraph
from pydantic import Field

from .catalog import Catalog

Mode = Literal["flat", "all-links", "matched-links"]
MODES = ("flat", "all-links", "matched-links")
WORD = re.compile(r"[a-z0-9]+")
STOP = {
    "a",
    "an",
    "and",
    "are",
    "at",
    "by",
    "can",
    "do",
    "does",
    "for",
    "from",
    "how",
    "i",
    "in",
    "is",
    "it",
    "my",
    "of",
    "on",
    "or",
    "the",
    "to",
    "what",
    "when",
    "where",
    "which",
    "with",
}


def tokens(text: str) -> list[str]:
    return WORD.findall(text.casefold())


def matches(question: list[str], cue: str) -> bool:
    phrase = tokens(cue)
    return bool(phrase) and any(
        question[i : i + len(phrase)] == phrase for i in range(len(question))
    )


class PolicySearch(BaseRetriever):
    catalog: Catalog = Field(frozen=True)

    @cached_property
    def postings(self) -> dict[str, list[int]]:
        index = defaultdict(list)
        for position, card in enumerate(self.catalog.cards):
            for word in set(tokens(f"{card.title} {card.body}")) - STOP:
                index[word].append(position)
        return dict(index)

    def _get_relevant_documents(self, query: str) -> list[Document]:
        scores = defaultdict(float)
        for word in sorted(set(tokens(query)) & self.postings.keys()):
            positions = self.postings[word]
            weight = math.log1p(len(self.catalog.cards) / len(positions))
            for position in positions:
                scores[position] += weight
        ranked = sorted(scores, key=lambda i: (-scores[i], self.catalog.cards[i].id))
        return [
            Document(
                page_content=self.catalog.cards[i].body, metadata={"id": self.catalog.cards[i].id}
            )
            for i in ranked
        ]


class Query(TypedDict):
    question: str
    mode: Mode
    limit: int


class State(Query, total=False):
    ranked: list[str]
    ids: list[str]


def build_graph(catalog: Catalog):
    by_id = {card.id: card for card in catalog.cards}
    search = PolicySearch(catalog=catalog)

    def rank(state: State):
        if state["mode"] not in MODES or not 1 <= state["limit"] <= 20:
            raise ValueError("Unknown mode or evidence limit outside 1..20")
        return {"ranked": [doc.metadata["id"] for doc in search.invoke(state["question"])]}

    def flat(state: State):
        return {"ids": state["ranked"][: state["limit"]]}

    def expand(state: State):
        seed = by_id[state["ranked"][0]]
        words = tokens(state["question"])
        refs = [
            link.target
            for link in seed.links
            if state["mode"] == "all-links" or any(matches(words, cue) for cue in link.cues)
        ]
        return {"ids": [seed.id, *refs][: state["limit"]]}

    graph = StateGraph(State, input_schema=Query)
    graph.add_node("rank", rank)
    graph.add_node("flat", flat)
    graph.add_node("expand", expand)
    graph.add_edge(START, "rank")
    graph.add_conditional_edges(
        "rank",
        lambda s: "flat" if s["mode"] == "flat" or not s["ranked"] else "expand",
        ["flat", "expand"],
    )
    graph.add_edge("flat", END)
    graph.add_edge("expand", END)
    return graph.compile()
