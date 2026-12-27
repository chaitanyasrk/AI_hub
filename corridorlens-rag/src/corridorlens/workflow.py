"""Resolve names, retrieve a chain of notices, and render supported directions."""

from typing import TypedDict

from langchain.tools import tool
from langgraph.graph import END, START, StateGraph

from .campus import Campus, Request, clock
from .search import Leg, PassageIndex, PlaceIndex, covering_window


class State(TypedDict, total=False):
    request: Request
    origin: dict
    destination: dict
    legs: tuple[Leg, ...] | None
    report: dict


def workflow(campus: Campus):
    places = PlaceIndex(campus)
    passages = PassageIndex(campus)
    names = {p.id: p.name for p in campus.places}

    @tool
    def read_notice(notice_id: str) -> dict:
        """Retrieve one facilities notice by its stable source ID."""
        return passages.by_id[notice_id].model_dump()

    def resolve(state: State):
        request = state["request"]
        return {
            "origin": places.resolve(request.origin),
            "destination": places.resolve(request.destination),
        }

    def decision(state: State):
        return "search" if state["origin"]["id"] and state["destination"]["id"] else "clarify"

    def clarify(state: State):
        return {
            "report": {
                "status": "needs_place",
                "origin": state["origin"],
                "destination": state["destination"],
                "answer": "Supply a place ID for each unresolved endpoint.",
            }
        }

    def search(state: State):
        request = state["request"]
        return {
            "legs": passages.route(
                state["origin"]["id"],
                state["destination"]["id"],
                request.minute,
                request.step_free,
                "timetable",
            )
        }

    def render(state: State):
        request, legs = state["request"], state["legs"]
        head = {
            "campus": campus.name,
            "origin": state["origin"]["id"],
            "destination": state["destination"]["id"],
            "depart": request.depart,
            "step_free": request.step_free,
        }
        if legs is None:
            return {
                "report": {
                    **head,
                    "status": "no_route",
                    "arrival": None,
                    "legs": [],
                    "answer": "No route fits the listed passage notices for the rest of this day.",
                }
            }
        now = request.minute
        steps = []
        sentences = []
        for leg in legs:
            notice = read_notice.invoke({"notice_id": leg.notice})
            window = covering_window(passages.by_id[leg.notice], leg)
            if window is None:
                raise ValueError("retrieved passage does not cover the planned traversal")
            wait = leg.start - now
            if wait:
                sentences.append(
                    f"Wait {wait} min at {names[leg.origin]} until {clock(leg.start)} [{leg.notice}]."
                )
            sentences.append(
                f"Take {notice['title']} to {names[leg.target]}, arriving {clock(leg.end)} [{leg.notice}]."
            )
            steps.append(
                {
                    "from": leg.origin,
                    "to": leg.target,
                    "start": clock(leg.start),
                    "end": clock(leg.end),
                    "wait_minutes": wait,
                    "notice": leg.notice,
                    "quote": notice["quote"],
                    "open_window": [clock(window.start), clock(window.end)],
                }
            )
            now = leg.end
        return {
            "report": {
                **head,
                "status": "found",
                "arrival": clock(now),
                "legs": steps,
                "answer": " ".join(sentences) or "You are already at the requested destination.",
            }
        }

    graph = StateGraph(State)
    for node in (resolve, clarify, search, render):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "resolve")
    graph.add_conditional_edges("resolve", decision, ["clarify", "search"])
    graph.add_edge("search", "render")
    graph.add_edge("render", END)
    graph.add_edge("clarify", END)
    return graph.compile()
