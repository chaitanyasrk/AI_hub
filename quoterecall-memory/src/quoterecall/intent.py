"""Retrieve the most similar labeled question for each supported commercial term."""

import json
import re
from functools import lru_cache

from sklearn.feature_extraction.text import TfidfVectorizer

from .domain import Term, fixture


class TermIndex:
    def __init__(self):
        examples = json.loads(fixture("phrases.json"))
        self.labels = [term for term, texts in examples.items() for _ in texts]
        self.encoder = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
        self.examples = self.encoder.fit_transform(
            text for texts in examples.values() for text in texts
        )

    def identify(self, question: str) -> Term | None:
        named_terms = {"price", "discount", "quantity"}.intersection(
            re.findall(r"[a-z]+", question.lower())
        )
        if len(named_terms) > 1:
            return None
        vector = self.encoder.transform([question])
        similarities = (self.examples @ vector.T).toarray().ravel()
        best = {}
        for label, score in zip(self.labels, similarities, strict=True):
            best[label] = max(best.get(label, 0.0), score)
        (term, top), (_, second), *_ = sorted(best.items(), key=lambda pair: -pair[1])
        if top < 0.26 or top - second < 0.10:
            return None
        return term


@lru_cache(maxsize=1)
def term_index() -> TermIndex:
    return TermIndex()
