import asyncio
import json

import pytest

from centshare.benchmark import benchmark, fixture
from centshare.pricing import allocate, scenarios
from centshare.scoring import CentAllocationMetric, LLMTestCase, Order
from centshare.workflow import graph


@pytest.fixture(scope="module")
def runner():
    return graph()


@pytest.mark.parametrize("case", fixture("proposals.json"), ids=lambda c: c["case"])
def test_labeled_drafts_through_workflow(runner, case):
    s = scenarios()[case["scenario"]]
    out = runner.invoke({"scenario": s, "mode": "direct", "raw": case["raw"]})["output"]
    assert (out["decision"] == "verified") == case["expected_verified"]
    assert out["score"]["exact"] == case["expected_verified"]
    assert (out["verified_plan"] is not None) == case["expected_verified"]


def test_delegate_protected_reordered_invalid_or_missing_even_at_zero(runner):
    s = scenarios()["all-protected"]

    def run(raw):
        return runner.invoke({"scenario": s, "mode": "delegate", "raw": raw})["output"]

    ok = run('{"header_cents":1,"protected":["B","A"]}')
    assert ok["decision"] == "verified" and ok["verified_plan"]["status"] == "insufficient_capacity"
    for raw in ("broken", '{"header_cents":1,"protected":["X"]}'):
        assert run(raw)["intent_issue"] == "invalid_instruction"
    s = scenarios()["zero"]
    missed = run('{"header_cents":0,"protected":[]}')
    assert missed["score"]["exact"] and missed["intent_issue"] == "instruction_mismatch"
    assert missed["verified_plan"] is None


def test_deepeval_public_interfaces():
    s = scenarios()["penny"]
    plan = allocate(s.quote, s.confirmed).plan.model_dump_json()
    metric = CentAllocationMetric()
    data = Order(quote=s.quote, intent=s.confirmed).model_dump_json()
    case = LLMTestCase(input=data, actual_output=plan, expected_output=plan)
    assert asyncio.run(metric.a_measure(case)) == 1.0
    assert metric.is_successful() and metric.__name__ == "Exact CPQ line allocation"
    with pytest.raises(ValueError, match="expected_output"):
        metric.measure(LLMTestCase(input=data, actual_output=plan))


def test_captured_benchmark_and_gates():
    report = benchmark()
    assert report["labeled_proposals"] == 31
    assert {k: v["false_accepts"] for k, v in report["checks"].items()} == {
        "balanced": 11,
        "within_bounds": 5,
        "exact": 0,
    }
    assert report["checks"]["exact"]["correct"] == 31
    assert report["modes"] == {
        "direct": {"runs": 8, "verified": 0},
        "delegate": {"runs": 8, "verified": 5},
    }
    captures = fixture("model-runs.json")["results"]
    assert len({(r["scenario"], r["mode"]) for r in captures}) == 16
    assert all(isinstance(json.loads(r["raw"]), dict) for r in captures)


def test_benchmark_counts_a_regressed_check(monkeypatch):
    from centshare.scoring import inspect as normal_inspect

    def regression(order, expected, raw):
        verdict = normal_inspect(order, expected, raw)
        return verdict.model_copy(update={"exact": False})

    monkeypatch.setattr("centshare.scoring.inspect", regression)
    assert benchmark()["checks"]["exact"]["false_rejects"] == 12
