"""Compare the two models on disjoint factory work orders before selecting one."""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from sklearn.linear_model import SGDClassifier

from .corpus import Corpus
from .model import evaluate, fit, predictor


class State(TypedDict, total=False):
    note: str
    baseline: SGDClassifier
    candidate: SGDClassifier
    scores: dict
    result: dict


def eligible(scores: dict) -> bool:
    source, target = scores["source_eval"], scores["target_eval"]
    return (
        target["candidate"]["balanced_accuracy"] >= 0.80
        and target["candidate"]["balanced_accuracy"] > target["baseline"]["balanced_accuracy"]
        and source["candidate"]["balanced_accuracy"]
        >= source["baseline"]["balanced_accuracy"] - 0.05
    )


def run(book: Corpus, note: str | None = None) -> dict:
    def train(state: State):
        return {"baseline": fit(book.rows("source_train"))}

    def adapt(state: State):
        return {"candidate": fit(book.rows("target_tune"), initial=state["baseline"])}

    def compare(state: State):
        scores = {}
        for split in ("source_eval", "target_eval"):
            scores[split] = {
                name: evaluate(book.rows(split), predictor(state[name]))
                for name in ("baseline", "candidate")
            }
        return {"scores": scores}

    def select(state: State, name: str):
        result = {"selected": name, "scores": state["scores"]}
        if "note" in state:
            result["queue"] = predictor(state[name]).invoke(state["note"])
        return {"result": result}

    graph = StateGraph(State)
    graph.add_node("train", train)
    graph.add_node("adapt", adapt)
    graph.add_node("compare", compare)
    graph.add_node("accept", lambda state: select(state, "candidate"))
    graph.add_node("retain", lambda state: select(state, "baseline"))
    graph.add_edge(START, "train")
    graph.add_edge("train", "adapt")
    graph.add_edge("adapt", "compare")
    graph.add_conditional_edges(
        "compare",
        lambda state: "accept" if eligible(state["scores"]) else "retain",
        ["accept", "retain"],
    )
    graph.add_edge("accept", END)
    graph.add_edge("retain", END)
    return graph.compile().invoke({"note": note} if note is not None else {})["result"]
