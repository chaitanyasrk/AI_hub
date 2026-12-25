"""Map operator descriptions to a SKU using the fixture parts glossary."""

import json
from functools import lru_cache
from importlib.resources import files

from sklearn.feature_extraction.text import TfidfVectorizer


@lru_cache(maxsize=1)
def glossary_index():
    parts = json.loads(files("gaugewindow").joinpath("data", "parts.json").read_bytes())
    vectorizer = TfidfVectorizer()
    vectors = vectorizer.fit_transform(parts.values())
    return list(parts), vectorizer, vectors


def identify(description: str) -> dict:
    codes, vectorizer, vectors = glossary_index()
    scores = (vectors @ vectorizer.transform([description]).T).toarray().ravel()
    ranked = sorted(zip(codes, scores, strict=True), key=lambda entry: (-entry[1], entry[0]))
    (code, best), (_, second) = ranked[:2]
    accepted = best >= 0.35 and best - second >= 0.12
    return {
        "sku": code if accepted else None,
        "candidates": [{"sku": sku, "score": round(float(score), 4)} for sku, score in ranked[:2]],
    }
