"""Exact linear bounds and equal-cost experiment selection for a finite switch game."""

from fractions import Fraction
from math import comb

from .models import Book, Receipt, Replay


def coefficient(n: int, mask: int, factor: int) -> Fraction:
    """Coefficient of a scenario's net price in a factor's permutation-average effect."""
    size = mask.bit_count()
    if mask & (1 << factor):
        return Fraction(1, n * comb(n - 1, size - 1))
    return Fraction(-1, n * comb(n - 1, size))


def attribute(values: list[int | Fraction], n: int) -> list[Fraction]:
    return [
        sum((coefficient(n, mask, i) * value for mask, value in enumerate(values)), Fraction())
        for i in range(n)
    ]


def envelope(book: Book) -> tuple[list[tuple[Fraction, Fraction]], Replay | None]:
    n = len(book.factors)
    lows = [Fraction() for _ in range(n)]
    highs = lows.copy()
    best_gain = Fraction()
    candidate = None
    for mask, scenario in sorted(book.table().items()):
        if isinstance(scenario, Receipt):
            lo = hi = scenario.net_cents
        else:
            lo, hi = scenario.lower_cents, scenario.upper_cents
        gain = Fraction()
        for i in range(n):
            weight = coefficient(n, mask, i)
            a, b = weight * lo, weight * hi
            lows[i] += min(a, b)
            highs[i] += max(a, b)
            gain += abs(weight) * (hi - lo)
        if gain > best_gain:
            best_gain = gain
            candidate = Replay(active=scenario.active, total_width_reduction_cents=gain)
    return list(zip(lows, highs, strict=True)), candidate
