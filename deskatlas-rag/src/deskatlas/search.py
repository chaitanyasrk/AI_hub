"""Rank individual paragraphs while comparing competing parent sections."""

import math
import re
from collections import Counter

from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

STOP = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "can",
    "do",
    "does",
    "for",
    "from",
    "how",
    "i",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "our",
    "the",
    "to",
    "we",
    "what",
    "when",
    "where",
    "which",
    "with",
}


def tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower())) - STOP


class ParagraphRetriever(BaseRetriever):
    documents: list[Document]

    def _get_relevant_documents(self, query: str) -> list[Document]:
        terms = tokens(query)
        words = [tokens(doc.page_content) for doc in self.documents]
        frequency = Counter(word for row in words for word in row)

        def weight(word: str) -> float:
            return 1 + math.log((1 + len(words)) / (1 + frequency[word]))

        def norm(vector: set[str]) -> float:
            return math.sqrt(sum(weight(w) ** 2 for w in sorted(vector)))

        scores = []
        for doc, row in zip(self.documents, words, strict=True):
            common = row & terms
            if common:
                score = sum(weight(w) ** 2 for w in sorted(common)) / (norm(row) * norm(terms))
                scores.append(
                    Document(
                        page_content=doc.page_content, metadata={**doc.metadata, "score": score}
                    )
                )
        return sorted(
            scores,
            key=lambda d: (-d.metadata["score"], d.metadata["source"], d.metadata["paragraph"]),
        )
