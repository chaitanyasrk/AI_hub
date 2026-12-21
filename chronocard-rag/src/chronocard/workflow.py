"""Retrieve topic documents, resolve a historical edition and quote the source."""

from typing import TypedDict

from langchain_core.documents import Document
from langchain_core.prompts import PromptTemplate
from langchain_core.retrievers import BaseRetriever
from langgraph.graph import END, START, StateGraph
from pydantic import TypeAdapter

from .ledger import Answer, Edition, Evidence, Ledger, Mode, Question, Topic, tokens


class TopicRetriever(BaseRetriever):
    topics: tuple[Topic, ...]

    def _get_relevant_documents(self, query: str) -> list[Document]:
        words = " " + " ".join(tokens(query)) + " "
        return [
            Document(page_content=" / ".join(topic.aliases), metadata={"topic": topic.id})
            for topic in self.topics
            if any(f" {' '.join(tokens(alias))} " in words for alias in topic.aliases)
        ]


class State(TypedDict, total=False):
    request: Question
    topics: tuple[str, ...]
    edition: Edition | None
    evidence: Evidence
    answer: Answer


def build_workflow(ledger: Ledger, mode: Mode = "both_clocks"):
    mode = TypeAdapter(Mode).validate_python(mode)
    retriever = TopicRetriever(topics=ledger.topics)

    def retrieve(state: State):
        matches = retriever.invoke(state["request"].question)
        return {"topics": tuple(sorted(d.metadata["topic"] for d in matches))}

    def topic_route(state: State):
        return "edition" if len(state["topics"]) == 1 else "clarify"

    def clarify(state: State):
        topics = state["topics"]
        return {
            "evidence": Evidence(
                status="ambiguous_topic" if topics else "unknown_topic", topics=topics
            )
        }

    def select_edition(state: State):
        query = state["request"]
        eligible = (
            e
            for e in ledger.editions
            if e.line == query.line
            and e.topic == state["topics"][0]
            and (mode == "event_only" or e.published <= query.as_of)
        )
        return {"edition": max(eligible, key=lambda e: e.published, default=None)}

    def extract(state: State):
        edition = state["edition"]
        topics = state["topics"]
        if edition is None:
            return {"evidence": Evidence(status="no_publication", topics=topics)}
        if mode == "publication_only":
            passage = next(reversed(edition.passages), None)
        else:
            passage = next((p for p in edition.passages if p.covers(state["request"].event)), None)
        return {
            "evidence": Evidence(
                status="cited" if passage else "no_period",
                topics=topics,
                edition=edition.id,
                published=edition.published,
                passage=passage,
            )
        }

    citation = PromptTemplate.from_template("{line}: {quote} [{edition}/{passage}]")

    def compose(state: State):
        evidence = state["evidence"]
        request = state["request"]
        if evidence.passage is not None:
            text = citation.format(
                line=request.line,
                quote=evidence.passage.text,
                edition=evidence.edition,
                passage=evidence.passage.id,
            )
        else:
            text = {
                "no_publication": f"No matching bulletin for {request.line} had been published by the cutoff.",
                "no_period": f"Edition {evidence.edition} has no entry covering the event time.",
                "unknown_topic": "The question matches no topic in the bulletin glossary.",
                "ambiguous_topic": "Choose one bulletin topic: " + ", ".join(evidence.topics) + ".",
            }[evidence.status]
        return {"answer": Answer(**evidence.model_dump(), request=request, text=text)}

    graph = StateGraph(State)
    graph.add_node("retrieve", retrieve)
    graph.add_node("clarify", clarify)
    graph.add_node("edition_lookup", select_edition)
    graph.add_node("extract", extract)
    graph.add_edge(START, "retrieve")
    graph.add_conditional_edges(
        "retrieve", topic_route, {"edition": "edition_lookup", "clarify": "clarify"}
    )
    graph.add_edge("edition_lookup", "extract")
    graph.add_node("compose", compose)
    graph.add_edge("extract", "compose")
    graph.add_edge("clarify", "compose")
    graph.add_edge("compose", END)
    return graph.compile()
