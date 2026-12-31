"""Match hard eligibility first, then maximize the summed similarity of visitor topics."""

from collections import deque

from langchain.tools import tool
from scipy.optimize import linear_sum_assignment
from sklearn.feature_extraction.text import TfidfVectorizer

from .models import Match, Plan, Shift, Shortage

Edges = dict[str, dict[str, int]]
MAX_FIT = 1000


@tool
def score_offers(shift: Shift, away: list[str]) -> Edges:
    """Find explicitly offered language/channel pairs and score their topic overlap."""
    absent = set(away)
    unknown = absent - {guide.id for guide in shift.guides}
    if unknown:
        raise ValueError(f"Unknown absent guide IDs: {', '.join(sorted(unknown))}")
    topics = [r.topic for r in shift.requests]
    profiles = [g.experience for g in shift.guides]
    # Use the entire roster so absences never change the feature space.
    features = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4)).fit_transform(
        topics + profiles
    )
    edges: Edges = {request.id: {} for request in shift.requests}
    for i, request in enumerate(shift.requests):
        for j, guide in enumerate(shift.guides, start=len(topics)):
            if guide.id in absent or not any(
                o.language == request.language and o.channel == request.channel
                for o in guide.offers
            ):
                continue
            similarity = features[i].multiply(features[j]).sum()
            edges[request.id][guide.id] = round(MAX_FIT * float(similarity))
    return edges


def pack(edges: Edges, selected: dict[str, str]) -> Plan:
    matches = [
        Match(request=r, guide=g, fit_milli=edges[r][g]) for r, g in sorted(selected.items())
    ]
    return Plan(
        matches=matches,
        waiting=sorted(edges.keys() - selected.keys()),
        covered=len(matches),
        total_fit_milli=sum(m.fit_milli for m in matches),
    )


def first_come(edges: Edges) -> Plan:
    used: set[str] = set()
    selected = {}
    for request, options in edges.items():
        available = options.keys() - used
        if available:
            guide = min(available, key=lambda g: (-options[g], g))
            selected[request] = guide
            used.add(guide)
    return pack(edges, selected)


def whole_shift(edges: Edges) -> Plan:
    requests = sorted(edges)
    guides = sorted({g for options in edges.values() for g in options})
    # One unassigned column per request guarantees a feasible zero-reward alternative.
    bonus = len(requests) * MAX_FIT + 1
    reward = [
        [bonus + edges[r][g] if g in edges[r] else -1 for g in guides] + [0] * len(requests)
        for r in requests
    ]
    rows, cols = linear_sum_assignment(reward, maximize=True)
    selected = {requests[i]: guides[j] for i, j in zip(rows, cols, strict=True) if j < len(guides)}
    return pack(edges, selected)


def explain_shortage(edges: Edges, best: Plan) -> Shortage | None:
    """Trace alternating paths from all unmatched requests in a maximum matching."""
    if not best.waiting:
        return None
    owner = {match.guide: match.request for match in best.matches}
    reached = set(best.waiting)
    neighbors: set[str] = set()
    pending = deque(best.waiting)
    while pending:
        request = pending.popleft()
        for guide in edges[request].keys() - neighbors:
            neighbors.add(guide)
            matched_request = owner[guide]
            # Each newly visited guide owns a distinct matched request.
            reached.add(matched_request)
            pending.append(matched_request)
    return Shortage(
        requests=sorted(reached),
        eligible_guides=sorted(neighbors),
        short_by=len(reached) - len(neighbors),
    )
