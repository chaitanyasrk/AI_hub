from collections import defaultdict
from collections.abc import Sequence

from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from sklearn.feature_extraction.text import TfidfVectorizer

from .models import Evidence, Invoice, Posting

WORD_OR_HYPHENATED_ID = r"(?u)\b[\w]+(?:-[\w]+)*\b"


class FlatSearch(BaseRetriever):
    """Retrieve once for the entire inquiry from documents already in scope."""

    records: tuple[Evidence, ...]
    limit: int

    def _get_relevant_documents(self, query: str) -> list[Document]:
        if not self.records:
            return []
        fields = ("text", "merchant", "invoice", "minor", "currency", "kind", "transaction")
        corpus = [
            " ".join(
                str(value) for name in fields if (value := getattr(doc, name, None)) is not None
            )
            for doc in self.records
        ]
        model = TfidfVectorizer(token_pattern=WORD_OR_HYPHENATED_ID, ngram_range=(1, 2))
        vectors = model.fit_transform(corpus)
        scores = (vectors @ model.transform([query]).T).toarray().ravel()
        ranked = sorted(
            zip(self.records, scores, strict=True), key=lambda pair: (-pair[1], pair[0].id)
        )
        return [
            Document(id=doc.id, page_content=doc.text)
            for doc, score in ranked[: self.limit]
            if score > 0
        ]


class Index:
    """Index the available context by transaction and by merchant invoice reference."""

    def __init__(self, records: Sequence[Evidence]):
        self.postings = defaultdict(list)
        self.invoices = defaultdict(list)
        for doc in sorted(records, key=lambda doc: doc.id):
            if isinstance(doc, Posting):
                self.postings[doc.transaction].append(doc)
            elif isinstance(doc, Invoice):
                self.invoices[(doc.merchant, doc.invoice)].append(doc)


def cited(state: str, transaction: str, docs: list, **details) -> dict:
    return {
        "transaction": transaction,
        "state": state,
        "citations": [d.id for d in docs],
        **details,
    }


def resolve(transaction: str, index: Index) -> dict:
    posts = index.postings.get(transaction, [])
    if not posts:
        return cited("missing_posting", transaction, [])
    post = posts[0]
    keys = {(p.merchant, p.invoice, p.terms) for p in posts}
    if len(keys) > 1:
        return cited("conflicting_postings", transaction, posts)
    if post.invoice is None:
        return cited("missing_reference", transaction, posts, merchant=post.merchant)
    link = {"merchant": post.merchant, "invoice": post.invoice}
    invoices = index.invoices.get((post.merchant, post.invoice), [])
    docs = [*posts, *invoices]
    if not invoices:
        return cited("missing_invoice", transaction, posts, **link)
    if len({i.terms for i in invoices}) > 1:
        return cited("conflicting_invoices", transaction, docs, **link)
    if post.terms != invoices[0].terms:
        return cited("terms_differ", transaction, docs, **link)
    return cited(
        "paired", transaction, docs, **link, amount_minor=post.minor, currency=post.currency
    )
