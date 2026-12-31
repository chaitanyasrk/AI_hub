from itertools import product

import pytest

from welcomeroster.models import Shift, load_shift
from welcomeroster.planner import explain_shortage, first_come, score_offers, whole_shift
from welcomeroster.workflow import build_graph


def assignment(plan):
    return {m.request: m.guide for m in plan.matches}


def test_joint_plan_reserves_the_only_two_remote_guides():
    report = build_graph().invoke({"shift": load_shift(), "away": []})["report"]
    assert assignment(report.first_come) == {"arrival": "alder", "badges": "ivy", "map": "cedar"}
    assert report.first_come.waiting == ["phone", "video"]
    assert assignment(report.whole_shift) == {
        "arrival": "birch",
        "badges": "ivy",
        "map": "elm",
        "phone": "cedar",
        "video": "alder",
    }
    assert report.shortage is None


def test_absence_has_a_checkable_shared_shortage():
    report = build_graph().invoke({"shift": load_shift(), "away": ["birch"]})["report"]
    assert report.whole_shift.waiting == ["video"]
    assert report.shortage.model_dump() == {
        "requests": ["arrival", "video"],
        "eligible_guides": ["alder"],
        "short_by": 1,
    }


def test_eligibility_is_a_language_and_channel_pair():
    raw = load_shift().model_dump(mode="json")
    raw["requests"][0].update(language="es", channel="video")
    raw["guides"][0]["experience"] = raw["requests"][0]["topic"]
    edges = score_offers.invoke({"shift": Shift.model_validate(raw), "away": []})
    assert not edges["arrival"]
    assert "alder" in edges["video"]


def test_absences_leave_other_similarity_scores_unchanged():
    shift = load_shift()
    full = score_offers.invoke({"shift": shift, "away": []})
    reduced = score_offers.invoke({"shift": shift, "away": ["alder", "alder"]})
    assert reduced == {
        r: {g: s for g, s in opts.items() if g != "alder"} for r, opts in full.items()
    }
    assert full["arrival"]["alder"] == 1000


def test_unknown_absence_is_rejected():
    with pytest.raises(ValueError, match="Unknown absent guide"):
        score_offers.invoke({"shift": load_shift(), "away": ["unknown"]})


def test_zero_guides_returns_exact_shortage():
    fixture = load_shift()
    shift = Shift(requests=fixture.requests, guides=())
    report = build_graph().invoke({"shift": shift, "away": []})["report"]
    assert report.whole_shift.covered == report.first_come.covered == 0
    assert report.shortage.eligible_guides == []
    assert report.shortage.short_by == len(shift.requests)


def test_row_order_only_changes_the_sequential_baseline():
    edges = {"spanish": {"alder": 1000, "birch": 1}, "portuguese": {"alder": 500}}
    reverse = dict(reversed(edges.items()))
    assert first_come(edges).covered == 1
    assert first_come(reverse).covered == 2
    assert whole_shift(edges) == whole_shift(reverse)


def test_secondary_objective_optimizes_total_topic_fit():
    edges = {"a": {"g1": 900, "g2": 850}, "b": {"g1": 750, "g2": 100}}
    best = whole_shift(edges)
    assert first_come(edges).covered == best.covered == 2
    assert best.total_fit_milli == 1600
    assert first_come(edges).total_fit_milli == 1000


def test_ties_reproducible_on_reordered_guide_and_request_input():
    edges = {"b": {"z": 0, "a": 0}, "a": {"z": 0, "a": 0}}
    reordered = {k: dict(reversed(v.items())) for k, v in reversed(edges.items())}
    assert whole_shift(edges) == whole_shift(reordered)
    assert assignment(first_come(edges))["b"] == "a"


def test_exhaustive_three_by_three_assignment_oracle():
    # All 512 eligibility graphs. Enumerate every feasible assignment with a separate solver.
    rq = ("r0", "r1", "r2")
    gs = ("g0", "g1", "g2")
    for mask in range(2**9):
        edges = {
            r: {
                g: (i * 131 + j * 317) % 1001 for j, g in enumerate(gs) if mask & (1 << (3 * i + j))
            }
            for i, r in enumerate(rq)
        }
        opt = (0, 0)
        for values in product(*(tuple(edges[r]) + (None,) for r in rq)):
            assigned = [g for g in values if g is not None]
            if len(set(assigned)) == len(assigned):
                fit = sum(edges[r][g] for r, g in zip(rq, values, strict=True) if g is not None)
                opt = max(opt, (len(assigned), fit))
        result = whole_shift(edges)
        assert (result.covered, result.total_fit_milli) == opt
        assert len({m.guide for m in result.matches}) == result.covered
        assert all(edges[m.request][m.guide] == m.fit_milli for m in result.matches)
        witness = explain_shortage(edges, result)
        if witness:
            neighbors = {g for r in witness.requests for g in edges[r]}
            assert neighbors == set(witness.eligible_guides)
            assert len(witness.requests) - len(neighbors) == witness.short_by == 3 - opt[0]
        else:
            assert opt[0] == 3
