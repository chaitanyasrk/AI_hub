"""A typed local scoring tool and a LangGraph decision on whether to suggest a queue."""

from typing import Literal, TypedDict

from langchain_core.tools import tool
from langgraph.graph import END, START, StateGraph

from .model import QUEUES, Cutoff, Message, Policy, Queue, Record, Router, Scores


class Decision(Record):
    action: Literal["suggest", "review"]
    reason: Literal["singleton", "multiple_queues", "empty_set", "no_vocabulary"]
    queue: Queue | None
    candidates: tuple[Queue, ...]
    top_queue: Queue
    probabilities: dict[Queue, float]


class State(TypedDict, total=False):
    message: Message
    scores: Scores
    candidates: tuple[Queue, ...]
    decision: Decision


def prediction_set(scores: Scores, thresholds: dict[str, Cutoff]) -> tuple[Queue, ...]:
    return tuple(q for q in QUEUES if 1.0 - scores.probabilities[q] <= thresholds[q].score)


def build_workflow(router: Router, policy: Policy):
    thresholds = router.thresholds(policy)

    @tool(args_schema=Message)
    def score_message(text: str) -> Scores:
        """Estimate probabilities for four banking support queues from fictional ticket text."""
        return router.score(text)

    def classify(state: State):
        scores = score_message.invoke(state["message"].model_dump())
        return {"scores": scores, "candidates": prediction_set(scores, thresholds)}

    def route(state: State):
        return (
            "suggest"
            if state["scores"].matched_vocabulary and len(state["candidates"]) == 1
            else "review"
        )

    def finish(state: State, action, reason, queue=None):
        probabilities = state["scores"].probabilities
        return {
            "decision": Decision(
                action=action,
                reason=reason,
                queue=queue,
                candidates=state["candidates"],
                top_queue=max(QUEUES, key=probabilities.__getitem__),
                probabilities=probabilities,
            )
        }

    def suggest(state: State):
        return finish(state, "suggest", "singleton", state["candidates"][0])

    def review(state: State):
        if not state["scores"].matched_vocabulary:
            reason = "no_vocabulary"
        else:
            reason = "multiple_queues" if state["candidates"] else "empty_set"
        return finish(state, "review", reason)

    graph = StateGraph(State)
    graph.add_node("classify", classify)
    graph.add_node("suggest", suggest)
    graph.add_node("review", review)
    graph.add_edge(START, "classify")
    graph.add_conditional_edges("classify", route, ["suggest", "review"])
    graph.add_edge("suggest", END)
    graph.add_edge("review", END)
    return graph.compile()
