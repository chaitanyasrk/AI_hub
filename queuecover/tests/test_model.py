from itertools import pairwise, permutations
from math import ceil
from statistics import median

import pytest
from pydantic import ValidationError

from queuecover.model import QUEUES, Corpus, Message, Policy, Router, Scores, cutoff, load_corpus
from queuecover.workflow import prediction_set


@pytest.mark.parametrize("text", [" ", "", "x" * 1001])
def test_message_boundaries(text):
    with pytest.raises(ValidationError):
        Message(text=text)


@pytest.mark.parametrize("target", [0, 100, True, "80"])
def test_target_is_an_integer_percentage(target):
    with pytest.raises(ValidationError):
        Policy(target=target)


def test_counts_and_disjointness():
    corpus = load_corpus()
    assert [len(corpus.partition(s)) for s in ("train", "calibration", "branch", "mobile")] == [
        48,
        32,
        20,
        20,
    ]
    rows = list(corpus.tickets)
    with pytest.raises(ValidationError, match="unique"):
        Corpus(
            tickets=[
                *rows,
                rows[0].model_copy(update={"id": "another", "text": rows[0].text.upper() + "!"}),
            ]
        )
    with pytest.raises(ValidationError, match="unique"):
        Corpus(tickets=[*rows, rows[0].model_copy(update={"text": "a unique message"})])
    with pytest.raises(ValidationError, match="examples in calibration"):
        Corpus(
            tickets=[t for t in rows if not (t.split == "calibration" and t.queue == "statements")]
        )


def test_evaluation_rows_cannot_change_fit_or_calibration():
    corpus = load_corpus()
    edited = Corpus(
        tickets=[
            t
            if t.split in ("train", "calibration")
            else t.model_copy(update={"text": f"changed {t.id}"})
            for t in corpus.tickets
        ]
    )
    a, b = Router.fit(corpus), Router.fit(edited)
    assert a.vocabulary.vocabulary_ == b.vocabulary.vocabulary_
    assert a.calibration == b.calibration
    assert a.score("monthly statement") == b.score("monthly statement")


@pytest.mark.parametrize(
    "n,target,expected_rank", [(8, 80, 8), (32, 80, 27), (9, 90, 9), (2, 99, 3), (0, 80, 1)]
)
def test_finite_sample_rank(n, target, expected_rank):
    scores = [k / (n + 1) for k in range(n)]
    result = cutoff(list(reversed(scores)), target)
    assert result.rank == expected_rank
    assert result.score == (1.0 if expected_rank > n else scores[expected_rank - 1])


def test_leave_one_out_exchangeable_rank():
    # Each item can be the unseen score. Test coverage averaged over its possible ranks.
    scores = [0.05, 0.09, 0.19, 0.27, 0.37, 0.41, 0.56, 0.61, 0.77, 0.91]
    for target in (10, 50, 80, 90, 99):
        included = [
            s <= cutoff(scores[:i] + scores[i + 1 :], target).score for i, s in enumerate(scores)
        ]
        assert sum(included) == ceil(len(scores) * target / 100)


def test_predictions_include_cutoff_ties_and_are_order_independent():
    scores = Scores(
        probabilities=dict(zip(QUEUES, (0.5, 0.25, 0.25, 0.0), strict=True)),
        matched_vocabulary=True,
    )
    for order in permutations((0.2, 0.75, 0.9)):
        common = cutoff(list(order), 50)
        assert common.score == median(order)
        assert prediction_set(scores, dict.fromkeys(QUEUES, common)) == QUEUES[:3]


def test_coverage_target_only_enlarges_sets():
    corpus = load_corpus()
    router = Router.fit(corpus)
    for method in ("pooled", "per_queue"):
        thresholds = [router.thresholds(Policy(method=method, target=t)) for t in (50, 80, 90, 99)]
        for ticket in corpus.partition("mobile"):
            scores = router.score(ticket.text)
            sets = [set(prediction_set(scores, limit)) for limit in thresholds]
            assert all(a <= b for a, b in pairwise(sets))
