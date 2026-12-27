"""Resolve endpoints independently, then search a time-dependent graph of notices."""

from collections import defaultdict
from dataclasses import dataclass
from heapq import heappop, heappush
from typing import Literal

from sklearn.feature_extraction.text import TfidfVectorizer

from .campus import Campus, Notice, Window

Policy = Literal["snapshot", "timetable"]


class PlaceIndex:
    def __init__(self, campus: Campus):
        self.codes = {p.id for p in campus.places}
        self.labels = [(p.id, text) for p in campus.places for text in (p.name, *p.aliases)]
        self.vectorizer = TfidfVectorizer(
            analyzer="char_wb", ngram_range=(2, 4), strip_accents="unicode"
        )
        self.vectors = self.vectorizer.fit_transform([text for _, text in self.labels])

    def resolve(self, text: str) -> dict:
        if text.upper() in self.codes:
            return {"id": text.upper(), "candidates": [text.upper()]}
        scores = (self.vectors @ self.vectorizer.transform([text]).T).toarray().ravel()
        by_place: dict[str, float] = {}
        for (code, _), score in zip(self.labels, scores, strict=True):
            by_place[code] = max(by_place.get(code, 0.0), float(score))
        ranked = sorted(by_place, key=lambda k: (-by_place[k], k))
        best = by_place[ranked[0]]
        candidates = [
            key for key in ranked if by_place[key] >= 0.42 and best - by_place[key] < 0.12
        ]
        return {"id": candidates[0] if len(candidates) == 1 else None, "candidates": candidates}


@dataclass(frozen=True)
class Leg:
    notice: str
    origin: str
    target: str
    start: int
    end: int


def departure(notice: Notice, arrival: int, at: int, policy: Policy) -> int | None:
    if policy == "snapshot":
        return arrival if any(w.start <= at < w.end for w in notice.windows) else None
    for window in notice.windows:
        begin = max(arrival, window.start)
        if begin + notice.minutes <= window.end:
            return begin
    return None


class PassageIndex:
    def __init__(self, campus: Campus):
        self.places = {p.id for p in campus.places}
        self.by_id = {n.id: n for n in campus.notices}
        self.edges: dict[str, list[tuple[str, Notice]]] = defaultdict(list)
        for n in sorted(campus.notices, key=lambda item: item.id):
            self.edges[n.origin].append((n.target, n))
            if n.two_way:
                self.edges[n.target].append((n.origin, n))

    def route(
        self, origin: str, target: str, at: int, step_free: bool, policy: Policy
    ) -> tuple[Leg, ...] | None:
        if origin not in self.places or target not in self.places:
            raise ValueError("unknown place ID")
        earliest = {origin: at}
        previous: dict[str, Leg] = {}
        pending = [(at, origin)]
        while pending:
            arrival, place = heappop(pending)
            if arrival != earliest[place]:
                continue
            if place == target:
                chain = []
                while place != origin:
                    leg = previous[place]
                    chain.append(leg)
                    place = leg.origin
                return tuple(reversed(chain))
            for neighbor, notice in self.edges.get(place, ()):
                if step_free and not notice.step_free:
                    continue
                begin = departure(notice, arrival, at, policy)
                if begin is None:
                    continue
                end = begin + notice.minutes
                if end < earliest.get(neighbor, float("inf")):
                    earliest[neighbor] = end
                    previous[neighbor] = Leg(notice.id, place, neighbor, begin, end)
                    heappush(pending, (end, neighbor))
        return None


def covering_window(notice: Notice, leg: Leg) -> Window | None:
    return next((w for w in notice.windows if w.start <= leg.start and leg.end <= w.end), None)
