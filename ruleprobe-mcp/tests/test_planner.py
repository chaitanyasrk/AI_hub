from itertools import combinations

import pytest

from ruleprobe.evaluation import build_replay, load_receipts
from ruleprobe.planner import Planner, Receipt, Request
from ruleprobe.pricing import load_menu
from ruleprobe.workflow import build_tool


@pytest.fixture(scope="module")
def step():
    return build_tool(Planner(load_menu()))


def plan(step, **kw):
    return step.invoke({"request": kw})


def receipt(probe, net_cents):
    return Receipt(probe=probe, net_cents=net_cents)


@pytest.mark.parametrize(
    "policy,depth,quote",
    [
        ("lookahead", 8, "EXACT-FRACTION"),
        ("lookahead", 1, "BLENDED"),
        ("greedy", 8, "BLENDED"),
        ("fixed", 8, "ROUNDING"),
    ],
)
def test_first_recommendation(step, policy, depth, quote):
    answer = plan(step, remaining=depth, policy=policy)
    exp = answer.next_quote
    assert len(answer.candidates) == 8 and not answer.agreed_settings
    assert answer.status == "test_next" and exp.quote.id == quote
    by_profile = {p: g.net_cents for g in exp.outcomes for p in g.profiles}
    assert by_profile == {p: v[quote] for p, v in load_receipts().items()}
    assert exp.separated_pairs == sum(
        by_profile[a] != by_profile[b] for a, b in combinations(by_profile, 2)
    )


def test_recorded_case_partial_then_identified(step):
    observations = [receipt("EXACT-FRACTION", 8785)]
    partial = plan(step, observations=observations)
    assert partial.agreed_settings == {"boundary": "inclusive", "rounding": "extended"}
    assert partial.next_quote.quote.id == "CART-CROSS"
    observations.append(receipt("CART-CROSS", 2800))
    final = plan(step, observations=observations, remaining=0)
    assert final.status == "identified" and final.candidates == ("cart-inclusive-extended",)
    assert final.next_quote is None
    assert plan(step, observations=[observations[1], observations[0], observations[1]]) == final


@pytest.mark.parametrize(
    "allowed,remaining,status",
    [
        ([], 8, "indistinguishable"),
        (["CONTROL"], 8, "indistinguishable"),
        (None, 0, "budget_exhausted"),
        (["ROUNDING"], 0, "budget_exhausted"),
    ],
)
def test_insufficient_evidence(step, allowed, remaining, status):
    answer = plan(step, allowed=allowed, remaining=remaining)
    assert answer.status == status and answer.next_quote is None
    assert len(answer.candidates) == 8


def test_allow_list_only_limits_future_experiments(step):
    answer = plan(step, observations=[receipt("ROUNDING", 14016)], allowed=["ROUNDING"])
    assert answer.status == "indistinguishable" and len(answer.candidates) == 4
    assert answer.agreed_settings == {"rounding": "unit"}
    next_plan = plan(step, observations=[receipt("ROUNDING", 14016)], allowed=["CART-CROSS"])
    assert next_plan.next_quote.quote.id == "CART-CROSS"


@pytest.mark.parametrize(
    "given",
    [
        [receipt("CONTROL", 2001)],
        [receipt("ROUNDING", 14016), receipt("ROUNDING", 14014)],
        [receipt("AT-BREAK", 8000), receipt("CART-EXACT", 4200)],
    ],
)
def test_irreducible_conflict_even_with_zero_budget(step, given):
    observations = [receipt("CONTROL", 2000), *given, *given]
    decision = plan(step, observations=observations, remaining=0)
    assert decision.status == "inconsistent" and not decision.candidates
    assert set(decision.conflict) == set(given)
    for r in decision.conflict:
        assert plan(step, observations=[x for x in decision.conflict if x != r]).candidates


@pytest.mark.parametrize(
    "kwargs", [{"allowed": ["MISSING"]}, {"observations": [receipt("MISSING", 100)]}]
)
def test_unknown_quote_rejected(step, kwargs):
    with pytest.raises(ValueError, match="MISSING"):
        plan(step, **kwargs)


def independent_minimum(records, columns, depth):
    # Enumerate decision trees using only the frozen CSV, independently of price calculation
    # and the planner's pair score. Return total remaining ambiguity and total calls.
    n = len(records)
    best = (n * n, 0)
    if depth:
        for key in columns:
            values = {row[key] for row in records}
            if len(values) < 2:
                continue
            children = [
                independent_minimum([r for r in records if r[key] == v], columns, depth - 1)
                for v in values
            ]
            best = min(best, (sum(a for a, _ in children), n + sum(count for _, count in children)))
    return best


@pytest.mark.parametrize("depth", [0, 1, 2, 3])
@pytest.mark.parametrize("allowed", [None, ("CART-CROSS", "AT-BREAK"), ("CONTROL",)])
def test_all_worlds_against_independent_decision_tree_search(step, depth, allowed):
    records = load_receipts()
    sim = build_replay(step)
    ambiguity = quotes = 0
    for name, recorded in records.items():
        state = sim.invoke(
            {"request": Request(remaining=depth, allowed=allowed), "recorded": recorded}
        )
        names = state["plan"].candidates
        observations = state["request"].observations
        assert name in names and len(observations) <= depth
        assert len({r.probe for r in observations}) == len(observations)
        assert set(names) == {
            p
            for p, row in records.items()
            if all(row[r.probe] == r.net_cents for r in observations)
        }
        ambiguity += len(names)
        quotes += len(observations)
    assert (ambiguity, quotes) == independent_minimum(
        list(records.values()), allowed or tuple(next(iter(records.values()))), depth
    )
