"""Fit a local pairwise price surrogate using only observed sandbox receipts."""

from langchain.tools import tool
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures

from .models import Book, Missing, Receipt


def switches(mask: int, n: int) -> list[int]:
    return [int(bool(mask & (1 << i))) for i in range(n)]


@tool
def estimate_prices(book: Book) -> list[int]:
    """Complete a quote table with bounded predictions from a pairwise ridge regression."""
    table = book.table()
    known = sorted(mask for mask, scenario in table.items() if isinstance(scenario, Receipt))
    missing = sorted(mask for mask, scenario in table.items() if isinstance(scenario, Missing))
    values = [0] * len(table)
    for mask in known:
        values[mask] = table[mask].net_cents
    if missing:
        n = len(book.factors)
        model = make_pipeline(
            PolynomialFeatures(2, interaction_only=True, include_bias=False), Ridge(alpha=0.1)
        )
        model.fit(
            [switches(mask, n) for mask in known], [values[mask] - values[0] for mask in known]
        )
        predictions = model.predict([switches(mask, n) for mask in missing])
        for mask, prediction in zip(missing, predictions, strict=True):
            s = table[mask]
            values[mask] = min(
                s.upper_cents, max(s.lower_cents, values[0] + round(float(prediction)))
            )
    return values
