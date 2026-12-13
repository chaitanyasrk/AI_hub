import numpy as np
import pytest
from langchain_core.runnables import RunnableLambda

from shiftlex.corpus import Corpus, Order, load_corpus
from shiftlex.model import evaluate, fit, predictor
from shiftlex.workflow import eligible, run


def test_partial_fit_starts_from_baseline_and_leaves_baseline_intact():
    book = load_corpus()
    original = fit(book.rows("source_train"))
    frozen = original.coef_.copy()
    candidate = fit(book.rows("target_tune"), initial=original)
    assert candidate.t_ > original.t_
    assert not np.array_equal(frozen, candidate.coef_)
    np.testing.assert_array_equal(frozen, original.coef_)


def test_abstention_is_counted_as_a_miss_and_scores_weight_queues_equally():
    rows = [
        Order(id=str(i), note=f"note {i}", split="source_eval", queue=q)
        for i, q in enumerate(["count", "count", "count", "label", "seal"])
    ]
    report = evaluate(rows, RunnableLambda(lambda note: "review" if note == "note 3" else "count"))
    assert report["recall"] == {"count": 1.0, "label": 0.0, "seal": 0.0}
    assert report["balanced_accuracy"] == pytest.approx(1 / 3)
    assert report["cases"][3] == {"id": "3", "expected": "label", "predicted": "review"}


def test_no_vocabulary_signal_returns_review():
    book = load_corpus()
    assert predictor(fit(book.rows("source_train"))).invoke("???") == "review"


@pytest.mark.parametrize(
    "old_target,new_target,old_source,new_source,choice",
    [
        (0.5, 0.8, 1.0, 0.95, True),
        (0.4, 0.79, 1.0, 1.0, False),
        (0.8, 0.8, 1.0, 1.0, False),
        (0.8, 0.9, 1.0, 0.94, False),
    ],
)
def test_selection_thresholds(old_target, new_target, old_source, new_source, choice):
    def scores(a, b):
        return {"baseline": {"balanced_accuracy": a}, "candidate": {"balanced_accuracy": b}}

    assert (
        eligible(
            {
                "target_eval": scores(old_target, new_target),
                "source_eval": scores(old_source, new_source),
            }
        )
        is choice
    )


def test_fixture_scores_and_target_prediction():
    report = run(load_corpus(), "reset requested for finch")
    assert (report["selected"], report["queue"]) == ("candidate", "label")
    target = report["scores"]["target_eval"]
    assert sum(c["predicted"] == c["expected"] for c in target["baseline"]["cases"]) == 5
    assert target["candidate"]["balanced_accuracy"] == 1
    assert all(m["balanced_accuracy"] == 1 for m in report["scores"]["source_eval"].values())


def test_bad_adaptation_falls_back_to_the_original_predictor():
    swap = {"label": "seal", "seal": "count", "count": "label"}
    book = load_corpus()
    rows = [
        r.model_copy(update={"queue": swap[r.queue]}) if r.split == "target_tune" else r
        for r in book.root
    ]
    report = run(Corpus(rows), "otter")
    assert report["selected"] == "baseline"
    assert report["queue"] == predictor(fit(book.rows("source_train"))).invoke("otter") == "review"
