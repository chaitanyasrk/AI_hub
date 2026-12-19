from typing import TypedDict

from langchain.tools import tool
from langgraph.graph import END, START, StateGraph

from .memory import Snapshot
from .models import Cue, Scan


class Input(TypedDict):
    cue: Cue


class State(Input, total=False):
    prediction: dict
    result: dict


def pickup_tool(snapshot: Snapshot):
    def recall(state: State):
        return {"prediction": snapshot.predict(state["cue"])}

    def inspect_active(state: State):
        prediction = state["prediction"]
        event = snapshot.latest[state["cue"]]
        if not prediction["qualified"]:
            reason = "weak_recall"
        elif prediction["candidate"] != event.shelf:
            reason = "shelf_disagrees"
        else:
            reason = "verified"
        return {
            "result": {
                "reason": reason,
                "shelf": event.shelf if reason == "verified" else None,
                "source_revision": event.revision,
            }
        }

    def inspect_inactive(state: State):
        event = snapshot.latest.get(state["cue"])
        if state["prediction"]["candidate"] is None:
            reason = "unknown_token"
        elif event is None:
            reason = "unseen_cue"
        else:
            reason = "released"
        return {
            "result": {
                "reason": reason,
                "shelf": None,
                "source_revision": event.revision if event is not None else None,
            }
        }

    def route(state: State):
        event = snapshot.latest.get(state["cue"])
        return "active" if event is not None and event.shelf is not None else "inactive"

    graph = StateGraph(State, input_schema=Input)
    graph.add_node("recall", recall)
    graph.add_node("active", inspect_active)
    graph.add_node("inactive", inspect_inactive)
    graph.add_edge(START, "recall")
    graph.add_conditional_edges("recall", route, ["active", "inactive"])
    graph.add_edge("active", END)
    graph.add_edge("inactive", END)
    app = graph.compile()

    @tool(args_schema=Scan)
    def locate_tote(cue: Cue) -> dict:
        """Return a pickup shelf only when the ordered scan and current receipt support it."""
        outcome = app.invoke({"cue": cue})
        return {
            "site": snapshot.settings.site,
            "at": snapshot.settings.at,
            **outcome["result"],
            "memory": outcome["prediction"],
        }

    return locate_tote
