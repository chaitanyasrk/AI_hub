"""Resolve natural-language labels, then retrieve cells under a selected header projection."""

import re
from typing import Literal

import numpy as np
from langchain.tools import tool
from langchain_core.documents import Document
from sklearn.feature_extraction.text import TfidfVectorizer

from .sheet import AXES, Sheet

View = Literal["leaves", "row_parents", "column_parents", "both"]
FIELDS = {
    "leaves": ("branch", "channel"),
    "row_parents": ("district", "branch", "channel"),
    "column_parents": ("branch", "record", "channel"),
    "both": AXES,
}


def tokens(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", text.casefold())


class LabelIndex:
    def __init__(self, terms: dict[str, list[str]]):
        pairs = [
            (label, tokens(term)) for label, aliases in terms.items() for term in (label, *aliases)
        ]
        if any(not words for _, words in pairs):
            raise ValueError("Searchable labels and aliases need at least one word")
        self.labels = [label for label, _ in pairs]
        self.lengths = np.array([len(words) for _, words in pairs])
        self.vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4))
        self.matrix = self.vectorizer.fit_transform([" ".join(words) for _, words in pairs])

    def match(self, words: list[str]) -> list[str]:
        scores = np.zeros(len(self.labels))
        for length in sorted(set(self.lengths)):
            windows = [" ".join(words[i : i + length]) for i in range(len(words) - length + 1)]
            if windows:
                mask = self.lengths == length
                sims = self.matrix[mask] @ self.vectorizer.transform(windows).T
                scores[mask] = sims.max(axis=1).toarray().ravel()
        cutoff = max(0.72, scores.max() - 0.065)
        return sorted(
            {label for label, score in zip(self.labels, scores, strict=True) if score >= cutoff}
        )


def lookup_tool(sheet: Sheet):
    @tool
    def find_cells(
        district: str, branch: str, record: str, channel: str, view: View
    ) -> list[Document]:
        """Return the worksheet cells compatible with the indexed headers."""
        query = {"district": district, "branch": branch, "record": record, "channel": channel}
        return [
            doc for doc in sheet.documents if all(doc.metadata[k] == query[k] for k in FIELDS[view])
        ]

    return find_cells
