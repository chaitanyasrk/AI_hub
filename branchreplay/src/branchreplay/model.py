"""Deterministic softmax fine-tuning and checkpoint replay on small text datasets."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from sklearn.feature_extraction.text import HashingVectorizer

from .corpus import QUEUES, SHARDS, SLICES, Corpus, Example, Ticket

EPOCHS = 4
FEATURES = 256
ENCODER = HashingVectorizer(n_features=FEATURES, alternate_sign=False, ngram_range=(1, 2))
Weights = NDArray[np.float64]
History = tuple[Weights, ...]


def probabilities(logits: Weights) -> Weights:
    exp = np.exp(logits - logits.max(axis=-1, keepdims=True))
    return exp / exp.sum(axis=-1, keepdims=True)


def advance(start: Weights, rows: tuple[Example, ...]) -> Weights:
    """Fixed rate and fixed order. Weights are the complete optimizer state."""
    if not rows:
        return start
    weights = start.copy()
    features = ENCODER.transform([row.text for row in rows]).toarray()
    labels = [QUEUES.index(row.queue) for row in rows]
    for _ in range(EPOCHS):
        for vector, target in zip(features, labels, strict=True):
            residual = probabilities(weights @ vector)
            residual[target] -= 1.0
            weights -= 0.8 * np.outer(residual, vector)
    weights.flags.writeable = False
    return weights


def replay(rows: tuple[Ticket, ...], shard: int, prefix: History) -> tuple[History, int]:
    history = list(prefix)
    updates = 0
    for idx in range(len(prefix) - 1, SLICES):
        batch = tuple(
            sorted((r for r in rows if r.shard == shard and r.slice == idx), key=lambda r: r.id)
        )
        history.append(advance(history[-1], batch))
        updates += len(batch) * EPOCHS
    return tuple(history), updates


@dataclass(frozen=True)
class Ensemble:
    rows: tuple[Ticket, ...]
    histories: tuple[History, ...]
    withdrawn: frozenset[str] = frozenset()

    def scores(self, texts: list[str]) -> Weights:
        vectors = ENCODER.transform(texts)
        return np.mean(
            [probabilities(vectors @ history[-1].T) for history in self.histories], axis=0
        )


def train_with_count(corpus: Corpus) -> tuple[Ensemble, int]:
    base = advance(np.zeros((len(QUEUES), FEATURES)), corpus.seed)
    rows = corpus.tuning
    runs = [replay(rows, shard, (base,)) for shard in range(SHARDS)]
    return Ensemble(rows, tuple(h for h, _ in runs)), sum(n for _, n in runs)


def train(corpus: Corpus) -> Ensemble:
    model, _ = train_with_count(corpus)
    return model


@dataclass(frozen=True)
class Repair:
    model: Ensemble
    starts: dict[int, int]
    updates: int


def withdraw(before: Ensemble, ids: frozenset[str]) -> Repair:
    active = {r.id for r in before.rows}
    unknown = ids - active - before.withdrawn
    if unknown:
        raise ValueError("unknown tuning IDs: " + ", ".join(sorted(unknown)))
    removed = [row for row in before.rows if row.id in ids]
    retained = tuple(row for row in before.rows if row.id not in ids)
    histories = list(before.histories)
    starts: dict[int, int] = {}
    for row in removed:
        starts[row.shard] = min(row.slice, starts.get(row.shard, row.slice))
    updates = 0
    for shard, idx in sorted(starts.items()):
        histories[shard], count = replay(retained, shard, histories[shard][: idx + 1])
        updates += count
    return Repair(Ensemble(retained, tuple(histories), before.withdrawn | ids), starts, updates)


def identical(left: Ensemble, right: Ensemble) -> bool:
    return all(
        np.array_equal(a, b)
        for x, y in zip(left.histories, right.histories, strict=True)
        for a, b in zip(x, y, strict=True)
    )
