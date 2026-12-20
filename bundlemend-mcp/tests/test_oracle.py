"""Compare every initial bundle and two priorities with exhaustive enumeration.

This fixture spells out the business rules independently of the catalog evaluator
and CP-SAT model, so both implementations cannot pass by omitting the same rule.
"""

from itertools import combinations

import pytest

from bundlemend.catalog import load_catalog
from bundlemend.workflow import build_tool

PRICES = {
    "CORE": 4000,
    "PLUS": 12000,
    "EXPORT": 2000,
    "GATE": 800,
    "AUDIT": 700,
    "LOCAL": 350,
    "SYNC": 950,
    "ARCHIVE": 600,
}
BUNDLES = [set(group) for size in range(len(PRICES) + 1) for group in combinations(PRICES, size)]
LOCKS = [set(), {"EXPORT", "PLUS", "GATE"}, {"SYNC", "LOCAL", "CORE"}, set(PRICES)]


def broken(bundle):
    rules = {
        "ONE-EDITION": len(bundle & {"CORE", "PLUS"}) == 1,
        "EXPORT-PATH": "EXPORT" not in bundle or bool(bundle & {"PLUS", "GATE"}),
        "GATE-AUDIT": "GATE" not in bundle or "AUDIT" in bundle,
        "ONE-MODE": len(bundle & {"LOCAL", "SYNC"}) <= 1,
        "SYNC-PATH": "SYNC" not in bundle or bool(bundle & {"PLUS", "GATE"}),
        "ARCHIVE-AUDIT": "ARCHIVE" not in bundle or "AUDIT" in bundle,
    }
    return {name for name, satisfied in rules.items() if not satisfied}


VIOLATIONS = [broken(bundle) for bundle in BUNDLES]
FEASIBLE = [bundle for bundle, bad in zip(BUNDLES, VIOLATIONS, strict=True) if not bad]


def check_explanation(core, before, frozen):
    rules = set(core.rules)
    included, omitted = set(core.must_select), set(core.must_omit)
    assert included <= frozen & before
    assert omitted <= frozen - before

    def possible(required_rules, keep, skip):
        return any(
            not bad & required_rules and keep <= b and not skip & b
            for b, bad in zip(BUNDLES, VIOLATIONS, strict=True)
        )

    assert not possible(rules, included, omitted)
    for rule in rules:
        assert possible(rules - {rule}, included, omitted)
    for sku in included:
        assert possible(rules, included - {sku}, omitted)
    for sku in omitted:
        assert possible(rules, included, omitted - {sku})


def score(bundle, before, objective):
    edits, price = len(bundle ^ before), sum(PRICES[s] for s in bundle)
    return (edits, price) if objective == "fewest_edits" else (price, edits)


@pytest.mark.parametrize("objective", ["fewest_edits", "lowest_price"])
def test_all_256_starting_bundles(objective):
    planner = build_tool(load_catalog())
    for index, before in enumerate(BUNDLES):
        frozen = LOCKS[index % len(LOCKS)]
        candidates = [b for b in FEASIBLE if not (b ^ before) & frozen]
        answer = planner.invoke(
            {"selected": sorted(before), "frozen": sorted(frozen), "objective": objective}
        )
        assert set(answer.initial_violations) == broken(before)
        assert answer.before_cents == sum(PRICES[s] for s in before)
        if not candidates:
            assert answer.status == "blocked" and answer.proposal is None
            check_explanation(answer.conflict, before, frozen)
            continue

        proposal = answer.proposal
        after = set(proposal.selected)
        assert after in candidates
        assert score(after, before, objective) == min(
            score(b, before, objective) for b in candidates
        )
        assert proposal.total_cents == sum(PRICES[s] for s in after)
        assert set(proposal.added) == after - before
        assert set(proposal.removed) == before - after
        assert answer.status == ("repair" if before != after else "unchanged")
        assert answer.conflict is None
