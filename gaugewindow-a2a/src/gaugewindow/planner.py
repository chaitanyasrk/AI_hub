"""Join independent offers using exact, half-open intervals."""

from itertools import product

from .calendar import Offer, Packet, Request


def slot(request: Request, line: Offer, gauge: Offer) -> dict | None:
    start = max(request.start, line.start, gauge.start)
    end = start + request.duration
    if line.bay != gauge.bay or end > min(request.end, line.end, gauge.end):
        return None
    return {
        "start": start,
        "end": end,
        "bay": line.bay,
        "line_offer": line.id,
        "gauge_offer": gauge.id,
    }


def reconcile(request: Request, line: Packet, gauge: Packet) -> dict:
    if (
        (line.role, gauge.role) != ("line", "gauge")
        or line.request != request
        or gauge.request != request
    ):
        raise ValueError("calendar replies do not match the assignment")
    if line.revision != gauge.revision:
        raise ValueError("calendar revisions differ; refresh both specialists")
    matches = [
        window
        for a, b in product(line.offers, gauge.offers)
        if (window := slot(request, a, b)) is not None
    ]
    matches.sort(
        key=lambda item: (item["start"], item["bay"], item["line_offer"], item["gauge_offer"])
    )
    if matches:
        reason = "common_window"
    elif not line.offers:
        reason = "no_line_offer"
    elif not gauge.offers:
        reason = "no_gauge_offer"
    elif {o.bay for o in line.offers}.isdisjoint(o.bay for o in gauge.offers):
        reason = "different_bays"
    else:
        reason = "insufficient_overlap"
    return {
        "revision": line.revision,
        "request": request.model_dump(),
        "status": "available" if matches else "no_window",
        "reason": reason,
        "slot": next(iter(matches), None),
        "feasible_pairs": len(matches),
        "offers": {
            "line": [o.model_dump() for o in line.offers],
            "gauge": [o.model_dump() for o in gauge.offers],
        },
    }
