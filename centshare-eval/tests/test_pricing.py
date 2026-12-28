from fractions import Fraction
from itertools import permutations, product

import pytest
from pydantic import ValidationError

from centshare.pricing import Intent, Line, Quote, Scenario, allocate, scenarios


def independent_quotas(nets, caps, target):
    """Enumerate binding sets and solve for a common proportional multiplier."""
    if target == sum(caps):
        return tuple(map(Fraction, caps))
    for binding in product((False, True), repeat=len(nets)):
        fixed = sum(cap for cap, hit in zip(caps, binding, strict=True) if hit)
        free = sum(net for net, hit in zip(nets, binding, strict=True) if not hit)
        if free and fixed <= target:
            multiplier = Fraction(target - fixed, free)
            guess = tuple(min(cap, net * multiplier) for net, cap in zip(nets, caps, strict=True))
            if sum(guess) == target:
                return guess
    raise AssertionError("no valid binding set")


def test_all_small_carts_against_minimum_squared_error_oracle():
    # Enumerate every allowed integer split. Prefer larger cents on earlier IDs for equal error.
    ids = ("A", "B", "C")
    options = [(net, cap) for net in range(1, 4) for cap in range(net + 1)]
    checked = 0
    for cart in product(options, repeat=3):
        nets, caps = zip(*cart, strict=True)
        quote = Quote(
            lines=tuple(
                Line(id=key, net_cents=n, floor_cents=n - c)
                for key, (n, c) in zip(ids, cart, strict=True)
            )
        )
        possibilities = list(product(*(range(cap + 1) for cap in caps)))
        for target in range(sum(caps) + 2):
            checked += 1
            result = allocate(quote, Intent(header_cents=target, protected=()))
            if target > sum(caps):
                assert result.plan.status == "insufficient_capacity" and not result.plan.lines
                continue
            ideal = independent_quotas(nets, caps, target)

            def cost(shares, ideal=ideal):
                error = sum(
                    (amount - exact) ** 2 for amount, exact in zip(shares, ideal, strict=True)
                )
                return (error, tuple(-value for value in shares))

            best = min((v for v in possibilities if sum(v) == target), key=cost)
            assert tuple(Fraction(result.quotas[k]) for k in ids) == ideal
            assert tuple(r.cents for r in result.plan.lines) == best
    assert checked == 3888


@pytest.mark.parametrize("key", list(scenarios()))
def test_reordering_quote_lines_preserves_plan_and_rounding(key):
    s = scenarios()[key]
    expected = allocate(s.quote, s.confirmed)
    for order in permutations(s.quote.lines):
        assert allocate(Quote(lines=order), s.confirmed) == expected


def test_reference_examples():
    examples = scenarios()
    rounded = allocate(examples["remainders"].quote, examples["remainders"].confirmed)
    assert rounded.quotas == {"A": "5/6", "B": "5/3", "C": "5/2"}
    assert rounded.remainder_cents_to == ("A", "B")
    failed = allocate(examples["short"].quote, examples["short"].confirmed)
    assert failed.capacity_cents == 80 and not failed.quotas and not failed.plan.lines


@pytest.mark.parametrize(
    "changes,problem",
    [
        ({"floor_cents": 10000}, "exceeds"),
        ({"net_cents": True}, "integer"),
        ({"floor_cents": -1}, "greater"),
        ({"net_cents": 10**15 + 1}, "less"),
        ({"id": "a"}, "pattern"),
        ({"discount": 20}, "Extra"),
    ],
)
def test_line_schema(changes, problem):
    with pytest.raises(ValidationError, match=problem):
        Line.model_validate({"id": "A", "net_cents": 500, "floor_cents": 0} | changes)


def test_invalid_quote_or_instruction():
    s = scenarios()["floor"]
    with pytest.raises(ValueError, match="duplicate quote"):
        Quote(lines=(s.quote.lines[0],) * 2)
    with pytest.raises(ValueError, match="at least"):
        Quote(lines=())
    with pytest.raises(ValueError, match="duplicate protected"):
        Intent(header_cents=5, protected=("A", "A"))
    with pytest.raises(ValueError, match="unknown protected IDs: X"):
        Scenario.model_validate(
            s.model_dump() | {"confirmed": {"header_cents": 0, "protected": ["X"]}}
        )
