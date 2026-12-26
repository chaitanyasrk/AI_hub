"""A LangGraph repair audit with a separately trained retained-data reference."""

from typing import TypedDict

import numpy as np
from langchain.tools import tool
from langgraph.graph import END, START, StateGraph

from .corpus import QUEUES, Corpus, Text
from .model import Ensemble, Repair, identical, train, train_with_count, withdraw


def routing_tool(model: Ensemble):
    @tool
    def route_ticket(text: Text) -> dict:
        """Suggest an operations queue for one fictional bank ticket."""
        scores = model.scores([text])[0]
        winner = int(np.argmax(scores))
        return {
            "queue": QUEUES[winner] if np.count_nonzero(scores == scores[winner]) == 1 else None,
            "scores": dict(zip(QUEUES, scores.round(6).tolist(), strict=True)),
        }

    return route_ticket


class State(TypedDict, total=False):
    corpus: Corpus
    before: Ensemble
    ids: frozenset[str]
    message: str
    repair: Repair
    reference: Ensemble
    reference_updates: int
    report: dict


def selective(state: State):
    return {"repair": withdraw(state["before"], state["ids"])}


def full_retrain(state: State):
    corpus = state["corpus"]
    retained = tuple(row for row in corpus.tuning if row.id not in state["ids"])
    model, updates = train_with_count(corpus.model_copy(update={"tuning": retained}))
    return {"reference": model, "reference_updates": updates}


def compare(state: State):
    repair = state["repair"]
    before, after, reference = state["before"], repair.model, state["reference"]
    corpus = state["corpus"]
    texts = [row.text for row in corpus.probes]
    labels = [row.queue for row in corpus.probes]
    predictions = {}
    for name, model in (("stale", before), ("selective", after), ("full", reference)):
        route = routing_tool(model)
        predictions[name] = [route.invoke({"text": text})["queue"] for text in texts]

    scores_after = after.scores(texts)
    scores_reference = reference.scores(texts)
    exact = identical(after, reference)
    if not exact or not np.array_equal(scores_after, scores_reference):
        raise RuntimeError("selective checkpoints or scores differ from the independent rebuild")

    return {
        "report": {
            "withdrawn": sorted(state["ids"]),
            "remaining_tuning_examples": len(after.rows),
            "restart_at_slice": {str(shard): idx for shard, idx in sorted(repair.starts.items())},
            "gradient_updates": {
                "stale": 0,
                "selective": repair.updates,
                "full": state["reference_updates"],
            },
            "all_checkpoints_equal_to_full": {
                "stale": identical(before, reference),
                "selective": exact,
            },
            "max_probe_score_difference": float(np.abs(scores_after - scores_reference).max()),
            "message": state["message"],
            "route": {
                name: routing_tool(model).invoke({"text": state["message"]})
                for name, model in (("stale", before), ("selective", after), ("full", reference))
            },
            "probes": len(texts),
            "correct": {
                name: sum(a == b for a, b in zip(values, labels, strict=True))
                for name, values in predictions.items()
            },
            "remaining_errors": [
                {"text": text, "expected": expected, "suggested": suggested}
                for text, expected, suggested in zip(
                    texts, labels, predictions["selective"], strict=True
                )
                if expected != suggested
            ],
        }
    }


def workflow():
    graph = StateGraph(State)
    graph.add_node("selective", selective)
    graph.add_node("full_retrain", full_retrain)
    graph.add_node("compare", compare)
    graph.add_edge(START, "selective")
    graph.add_edge(START, "full_retrain")
    graph.add_edge(["selective", "full_retrain"], "compare")
    graph.add_edge("compare", END)
    return graph.compile()


def audit(corpus: Corpus, ids: frozenset[str], message: str) -> dict:
    return workflow().invoke(
        {"corpus": corpus, "ids": ids, "message": message, "before": train(corpus)}
    )["report"]
