"""A single correlation matrix with ordered random token codes and additive edits."""

import numpy as np

from .models import Cue, Event, Ledger, Settings

MIN_SCORE = 0.50
MIN_MARGIN = 0.10


class Snapshot:
    def __init__(self, ledger: Ledger, settings: Settings):
        self.settings = settings
        self.shelves = tuple(sorted(ledger.shelves))
        tokens = sorted(ledger.tokens)
        width = settings.width
        rng = np.random.Generator(np.random.PCG64(settings.seed))
        token_codes = 2 * rng.integers(0, 2, size=(len(tokens), width), dtype=np.int64) - 1
        self.tokens = dict(zip(tokens, token_codes, strict=True))
        self.values = 2 * rng.integers(0, 2, size=(len(self.shelves), width), dtype=np.int64) - 1
        self.matrix = np.zeros((3 * width, width), dtype=np.int64)
        self.latest: dict[Cue, Event] = {}
        updates = {
            e.revision: e
            for e in ledger.events
            if e.site == settings.site and e.revision <= settings.at
        }
        for _, event in sorted(updates.items()):
            old = self.latest.get(event.cue)
            key = self.encode(event.cue)
            if settings.policy == "edit" and old is not None and old.shelf is not None:
                self.matrix -= np.outer(key, self.values[self.shelves.index(old.shelf)])
            if event.shelf is not None:
                self.matrix += np.outer(key, self.values[self.shelves.index(event.shelf)])
            self.latest[event.cue] = event

    def encode(self, cue: Cue):
        return np.concatenate([self.tokens[token] for token in cue])

    def predict(self, cue: Cue) -> dict:
        if not self.tokens.keys() >= set(cue):
            return {"candidate": None, "score": None, "margin": None, "qualified": False}
        # Integer accumulation makes reversing a write exact. Scale only at readout.
        scores = self.values @ (self.encode(cue) @ self.matrix) / (3 * self.settings.width**2)
        # Stable ordering makes the raw tie break explicit. Ties fail the margin test.
        order = np.argsort(-scores, kind="stable")
        first, second = order[:2]
        score = float(scores[first])
        margin = score - float(scores[second])
        return {
            "candidate": self.shelves[first],
            "score": round(score, 6),
            "margin": round(margin, 6),
            "qualified": score >= MIN_SCORE and margin >= MIN_MARGIN,
        }
