from fractions import Fraction
from itertools import permutations, product
from math import factorial

import pytest

from cartcoalition.attribution import attribute, envelope
from cartcoalition.models import Book, Missing, Receipt, load_book
from cartcoalition.surrogate import estimate_prices
from cartcoalition.workflow import build_graph, direction


def by_order(values, n):
    # Independent oracle: toggle factors along every order and average each observed price change.
    totals = [0] * n
    for order in permutations(range(n)):
        mask = 0
        for factor in order:
            changed = mask | (1 << factor)
            totals[factor] += values[changed] - values[mask]
            mask = changed
    return [Fraction(t, factorial(n)) for t in totals]


@pytest.mark.parametrize("n", range(1, 7))
def test_coefficients_match_brute_force_permutations(n):
    prices = [(m * 23 + m * m * 41) % 1627 for m in range(2**n)]
    expected = by_order(prices, n)
    assert attribute(prices, n) == expected
    assert sum(expected) == prices[-1] - prices[0]


def test_full_history_corrects_direction_despite_matching_total():
    report = build_graph().invoke({"book": load_book(complete=True)})["report"]
    assert report["status"] == "identified" and report["next_replay"] is None
    effects = report["effects"]
    assert [int(e["lower_cents"]) for e in effects] == [-4500, -7000, 500]
    assert [e["standalone_cents"] for e in effects] == [-4000, -5000, -2000]
    assert sum(e["standalone_cents"] for e in effects) == report["net_change_cents"] == -11000
    assert all(
        e["lower_cents"] == e["upper_cents"] == e["ridge_estimate_cents"] == e["midpoint_cents"]
        for e in effects
    )
    assert [e["direction"] for e in effects] == ["decrease", "decrease", "increase"]


def test_partial_book_and_receipts_stay_distinct():
    report = build_graph().invoke({"book": load_book()})["report"]
    assert report["next_replay"] == {
        "active": ["volume", "term"],
        "total_width_reduction_cents": "20000/3",
    }
    assert report["effects"][-1]["direction"] == "uncertain"
    assert report["status"] == "bounded"
    assert sum(Fraction(e["ridge_estimate_cents"]) for e in report["effects"]) == -11000
    assert sum(Fraction(e["midpoint_cents"]) for e in report["effects"]) == -11000
    for s in report["scenarios"]:
        if s["source"] == "receipt":
            assert s["used_cents"] == s["net_cents"] and s["receipt"].startswith("SBX-")
        else:
            assert s["lower_cents"] <= s["used_cents"] <= s["upper_cents"] and "receipt" not in s


def test_extrema_reachable_at_independent_bounds():
    truth = load_book(complete=True)
    sizes = range(1, 7)
    unknown = {
        m: Missing(
            active=truth.table()[m].active, lower_cents=80000 + m, upper_cents=100000 - 2 * m
        )
        for m in sizes
    }
    book = Book(
        factors=truth.factors, scenarios=tuple(unknown.get(m, s) for m, s in truth.table().items())
    )
    bounds, _ = envelope(book)
    corners = []
    for bits in product((0, 1), repeat=6):
        values = (
            [truth.table()[0].net_cents]
            + [
                (unknown[m].lower_cents, unknown[m].upper_cents)[bit]
                for m, bit in zip(sizes, bits, strict=True)
            ]
            + [truth.table()[7].net_cents]
        )
        corners.append(by_order(values, 3))
    assert bounds == [
        (min(row[i] for row in corners), max(row[i] for row in corners)) for i in range(3)
    ]


def test_suggested_reduction_exact_for_any_price():
    partial = load_book()
    table = partial.table()
    current, chosen = envelope(partial)

    def width(bounds):
        return sum(hi - lo for lo, hi in bounds)

    gains = []
    for m, s in table.items():
        if isinstance(s, Missing):
            for price in (s.lower_cents, (s.lower_cents + s.upper_cents) // 2, s.upper_cents):
                substitute = Receipt(active=s.active, receipt="new", net_cents=price)
                book = Book(
                    factors=partial.factors,
                    scenarios=tuple(substitute if k == m else v for k, v in table.items()),
                )
                other, _ = envelope(book)
                gain = width(current) - width(other)
                gains.append(gain)
                if chosen.active == s.active:
                    assert gain == chosen.total_width_reduction_cents
    assert max(gains) == chosen.total_width_reduction_cents


def test_later_candidate_with_larger_gain_replaces_first():
    raw = load_book().model_dump(mode="json")
    raw["scenarios"][3].update(lower_cents=84999, upper_cents=85001)
    _, chosen = envelope(Book.model_validate(raw))
    assert chosen.active == ("volume", "channel")


def test_reordering_rows_and_switches_preserves_effects():
    book = load_book()
    raw = book.model_dump(mode="json")
    raw["factors"].reverse()
    raw["scenarios"].reverse()
    graph = build_graph()
    before = graph.invoke({"book": book})["report"]
    after = graph.invoke({"book": Book.model_validate(raw)})["report"]
    assert {e["factor"]: e for e in before["effects"]} == {e["factor"]: e for e in after["effects"]}
    assert before["next_replay"] == after["next_replay"]


def test_degenerate_limits_no_replay_and_unobserved_singleton():
    raw = load_book(complete=True).model_dump(mode="json")
    raw["scenarios"][1] = {"active": ["volume"], "lower_cents": 96000, "upper_cents": 96000}
    report = build_graph().invoke({"book": Book.model_validate(raw)})["report"]
    assert report["status"] == "identified" and report["next_replay"] is None
    assert report["effects"][0]["standalone_cents"] is None
    assert report["scenarios"][1]["source"] == "bounded_estimate"


def test_bounds_clip_unsupported_predictions():
    raw = load_book().model_dump(mode="json")
    raw["scenarios"][3].update(lower_cents=0, upper_cents=1)
    raw["scenarios"][5].update(lower_cents=999999999999, upper_cents=1000000000000)
    v = estimate_prices.invoke({"book": Book.model_validate(raw)})
    assert (v[3], v[5]) == (1, 999999999999)


@pytest.mark.parametrize(
    "bounds,expected", [((-1, 0), "uncertain"), ((0, 1), "uncertain"), ((0, 0), "unchanged")]
)
def test_zero_boundary(bounds, expected):
    assert direction(*bounds) == expected
