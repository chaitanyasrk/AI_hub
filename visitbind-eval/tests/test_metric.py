import asyncio
from collections import Counter
from itertools import permutations

import pytest

from visitbind.benchmark import benchmark, cases, check, sessions
from visitbind.ledger import Draft, replay
from visitbind.scoring import LLMTestCase, VisitEvidenceMetric, compare, f1
from visitbind.workflow import workflow


@pytest.mark.parametrize("c", cases().values(), ids=lambda c: c.id)
def test_labeled_drafts(c):
    result = check(workflow(), sessions()[c.session], c.draft.model_dump_json())
    assert (result["audit"]["decision"] == "pass") == c.should_pass
    assert bool(result["handoff"]) == c.should_pass


def test_all_six_time_assignments_only_one_release():
    session = sessions()["two-visits"]
    ref = replay(session)
    for slots in permutations(f.slot for f in ref.facts):
        candidate = Draft(
            facts=tuple(
                f.model_copy(update={"slot": s}) for f, s in zip(ref.facts, slots, strict=True)
            )
        )
        result = compare(ref, candidate.model_dump_json())
        assert result.token_f1 == 1
        assert (result.decision == "pass") == (candidate == ref)


def test_duplicate_and_wrong_receipt_are_distinguished():
    cs = cases()
    ref = cs["correct"].draft
    dup = compare(ref, cs["duplicate"].draft.model_dump_json())
    assert dup.evidence_f1 == pytest.approx(6 / 7)
    assert not dup.missing and dup.unsupported == (ref.facts[2],)
    swapped = compare(ref, cs["swapped-receipts"].draft.model_dump_json())
    assert swapped.fact_f1 == swapped.token_f1 == 1
    assert swapped.evidence_f1 == pytest.approx(1 / 3)
    assert len(swapped.missing) == len(swapped.unsupported) == 2


def test_empty_inputs_and_failed_parses():
    assert f1(Counter(), Counter()) == 1
    ref = Draft(facts=())
    assert compare(ref, '{"facts":[]}').decision == "pass"
    assert compare(ref, "{").error == "invalid_json"
    bad = compare(ref, "{}")
    assert bad.error == "invalid_schema" and not bad.missing and not bad.unsupported


def test_deepeval_metric_sync_async_and_reuse():
    ref = cases()["correct"].draft.model_dump_json()
    metric = VisitEvidenceMetric()
    assert metric.__name__ == "Appointment evidence F1"
    assert not metric.is_successful()
    ok = LLMTestCase(input="fixture", expected_output=ref, actual_output=ref)
    assert asyncio.run(metric.a_measure(ok)) == 1 and metric.is_successful()
    assert (
        metric.measure(LLMTestCase(input="fixture", expected_output=ref, actual_output=None)) == 0
    )
    assert not metric.is_successful()
    assert metric.reason == "invalid_json"
    with pytest.raises(ValueError, match="expected_output"):
        metric.measure(LLMTestCase(input="fixture", actual_output=ref))


def test_capture_and_benchmark():
    data = benchmark()
    assert data["correct_decisions"] == len(data["cases"]) == 19
    assert data["wrong_drafts_with_perfect_token_f1"] == 4
    results = data["model_results"]
    assert set(results) == set(sessions())
    assert all(item["audit"]["decision"] == "review" for item in results.values())
    assert results["superseded"]["audit"]["unsupported"]
    assert results["two-visits"]["audit"]["error"] == "invalid_json"


def test_deepeval_evaluate_runner():
    from deepeval import evaluate
    from deepeval.evaluate.configs import AsyncConfig, CacheConfig, DisplayConfig

    suite = cases()
    reference = suite["correct"].draft.model_dump_json()
    test_cases = [
        LLMTestCase(
            input="two visits",
            expected_output=reference,
            actual_output=suite[name].draft.model_dump_json(),
        )
        for name in ("correct", "swapped-times")
    ]
    report = evaluate(
        test_cases=test_cases,
        metrics=[VisitEvidenceMetric()],
        async_config=AsyncConfig(run_async=False),
        display_config=DisplayConfig(
            show_indicator=False, print_results=False, inspect_after_run=False
        ),
        cache_config=CacheConfig(write_cache=False, use_cache=False),
    )
    assert [r.success for r in report.test_results] == [True, False]
    assert [r.metrics_data[0].score for r in report.test_results] == pytest.approx([1, 1 / 3])
