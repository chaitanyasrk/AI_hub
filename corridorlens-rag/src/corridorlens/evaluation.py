"""Measure both the claimed arrival and support for each leg in the itinerary."""

import json
from collections import Counter
from importlib.resources import files

from .campus import Campus, Request, clock, load
from .search import Leg, PassageIndex, covering_window


def cases() -> list[dict]:
    return json.loads(files("corridorlens").joinpath("data", "journeys.json").read_bytes())


def supported(index: PassageIndex, request: Request, legs: tuple[Leg, ...]) -> bool:
    place, now = request.origin, request.minute
    for leg in legs:
        notice = index.by_id.get(leg.notice)
        if notice is None:
            return False
        direction = (leg.origin, leg.target)
        forward = direction == (notice.origin, notice.target)
        reverse = notice.two_way and direction == (notice.target, notice.origin)
        if not (forward or reverse) or place != leg.origin or leg.start < now:
            return False
        if leg.end != leg.start + notice.minutes or covering_window(notice, leg) is None:
            return False
        if request.step_free and not notice.step_free:
            return False
        place, now = leg.target, leg.end
    return place == request.destination


def evaluate(campus: Campus, examples: list[dict]) -> dict:
    index = PassageIndex(campus)
    results = []
    counts = {
        name: Counter({"correct": 0, "unsupported": 0, "missed": 0, "wrong_arrival": 0})
        for name in ("snapshot", "timetable")
    }
    for case in examples:
        request = Request.model_validate(case["request"])
        row = {"case": case["name"], "expected": case["arrival"]}
        for policy, metrics in counts.items():
            legs = index.route(
                request.origin, request.destination, request.minute, request.step_free, policy
            )
            arrival = None if legs is None else clock(legs[-1].end if legs else request.minute)
            if legs is not None and not supported(index, request, legs):
                outcome = "unsupported"
            elif arrival == case["arrival"]:
                outcome = "correct"
            elif legs is None:
                outcome = "missed"
            else:
                outcome = "wrong_arrival"
            metrics[outcome] += 1
            row[policy] = {"arrival": arrival, "outcome": outcome}
        results.append(row)
    return {"journeys": len(results), "methods": counts, "results": results}


def benchmark() -> dict:
    return evaluate(load(), cases())
