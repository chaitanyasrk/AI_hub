"""Train on branch examples and calibrate sets on an independent labeled split."""

import csv
import re
from dataclasses import dataclass
from importlib.resources import files
from typing import Annotated, Literal, Self, get_args

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

Queue = Literal["cash_machine", "card_delivery", "statements", "transfer_trace"]
Split = Literal["train", "calibration", "branch", "mobile"]
Method = Literal["pooled", "per_queue"]
QUEUES = tuple(sorted(get_args(Queue)))


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


class Message(Record):
    text: Annotated[str, Field(min_length=1, max_length=1000)]


class Ticket(Message):
    id: Annotated[str, Field(min_length=1, max_length=100)]
    split: Split
    queue: Queue


class Corpus(Record):
    tickets: tuple[Ticket, ...]

    def partition(self, split: Split) -> tuple[Ticket, ...]:
        return tuple(t for t in self.tickets if t.split == split)

    @model_validator(mode="after")
    def check_splits(self) -> Self:
        ids = {t.id for t in self.tickets}
        texts = {tuple(re.findall(r"\w+", t.text.casefold())) for t in self.tickets}
        if len(ids) != len(self.tickets) or len(texts) != len(self.tickets):
            raise ValueError("ticket IDs and normalized texts must be unique across splits")
        for split in get_args(Split):
            if {t.queue for t in self.partition(split)} != set(QUEUES):
                raise ValueError(f"each queue needs examples in {split}")
        return self


def load_corpus() -> Corpus:
    data = files("queuecover").joinpath("data/tickets.csv")
    with data.open("r", encoding="utf-8", newline="") as stream:
        return Corpus.model_validate({"tickets": list(csv.DictReader(stream))})


class Policy(Record):
    target: Annotated[int, Field(strict=True, ge=1, le=99)] = 80
    method: Method = "pooled"


class Cutoff(Record):
    count: int
    rank: int
    score: float


def cutoff(scores: list[float], target: int) -> Cutoff:
    """Select the finite-sample order statistic, including ties at prediction time."""
    n = len(scores)
    rank = ((n + 1) * target + 99) // 100
    # The score 1 - p cannot exceed 1, so this also handles the n+1 rank.
    score = 1.0 if rank > n else sorted(scores)[rank - 1]
    return Cutoff(count=n, rank=rank, score=score)


class Scores(Record):
    probabilities: dict[Queue, float]
    matched_vocabulary: bool


@dataclass
class Router:
    vocabulary: TfidfVectorizer
    classifier: LogisticRegression
    calibration: dict[str, list[float]]

    @classmethod
    def fit(cls, corpus: Corpus) -> Self:
        training = corpus.partition("train")
        vocabulary = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
        features = vocabulary.fit_transform(t.text for t in training)
        classifier = LogisticRegression(alpha=1.0 / 6.0, solver="lbfgs", max_iter=500)
        classifier.fit(features, [t.queue for t in training])
        scores = {q: [] for q in QUEUES}
        router = cls(vocabulary, classifier, scores)
        for ticket in corpus.partition("calibration"):
            p = router.score(ticket.text).probabilities[ticket.queue]
            scores[ticket.queue].append(1.0 - p)
        return router

    def score(self, text: str) -> Scores:
        features = self.vocabulary.transform([text])
        (row,) = self.classifier.predict_proba(features)
        return Scores(
            probabilities=dict(zip(self.classifier.classes_, row, strict=True)),
            matched_vocabulary=bool(features.nnz),
        )

    def thresholds(self, policy: Policy) -> dict[str, Cutoff]:
        if policy.method == "pooled":
            common = cutoff(
                [s for group in self.calibration.values() for s in group], policy.target
            )
            return dict.fromkeys(QUEUES, common)
        return {q: cutoff(self.calibration[q], policy.target) for q in QUEUES}
