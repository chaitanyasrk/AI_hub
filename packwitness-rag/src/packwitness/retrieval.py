"""Rank scoped records and collect the document trail for a particular evidence policy."""

from collections import defaultdict

from langchain.tools import tool
from langchain_core.documents import Document
from sklearn.feature_extraction.text import TfidfVectorizer

from .models import Copy, Mode, Query, Register


class Index:
    def __init__(self, register: Register):
        docs = sorted(register.entries, key=lambda d: d.id)
        self.entries = {d.id: d for d in docs}
        self.documents = [
            Document(
                page_content=d.text, metadata={"id": d.id, "lot": d.lot, "attribute": d.attribute}
            )
            for d in docs
        ]
        self.scopes = defaultdict(list)
        for i, d in enumerate(docs):
            self.scopes[(d.lot, d.attribute)].append(i)
        self.vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4))
        self.matrix = self.vectorizer.fit_transform([d.page_content for d in self.documents])

    def scope_ids(self, query: Query) -> list[str]:
        return [
            self.documents[i].metadata["id"]
            for i in self.scopes.get((query.lot, query.attribute), [])
        ]

    def rank(self, query: Query) -> list[str]:
        positions = self.scopes.get((query.lot, query.attribute), [])
        if not positions:
            return []
        query_vector = self.vectorizer.transform([query.question])
        scores = (self.matrix[positions] @ query_vector.T).toarray().ravel()
        ranked = sorted(
            (
                (float(score), self.documents[pos].metadata["id"])
                for pos, score in zip(positions, scores, strict=True)
                if score > 0
            ),
            key=lambda pair: (-pair[0], pair[1]),
        )
        return [doc_id for _, doc_id in ranked[: query.k]]


def retrieval_tool(index: Index):
    @tool
    def retrieve(query: Query) -> list[str]:
        """Return the highest ranked packaging records for the specified lot and attribute."""
        return index.rank(query)

    return retrieve


def collect(
    index: Index, query: Query, seeds: list[str], mode: Mode
) -> tuple[list[str], list[str]]:
    pending = list(index.scope_ids(query) if mode == "register" else seeds)
    seen = set()
    missing = set()
    while pending:
        doc_id = pending.pop()
        if doc_id in seen:
            continue
        seen.add(doc_id)
        doc = index.entries.get(doc_id)
        if doc is None:
            missing.add(doc_id)
        elif mode != "flat" and isinstance(doc, Copy):
            pending.extend(doc.parents)
    return sorted(seen - missing), sorted(missing)
