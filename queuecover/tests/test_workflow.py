import pytest

from queuecover.evaluation import evaluate, metrics
from queuecover.model import QUEUES, Message, Policy, Router, load_corpus
from queuecover.workflow import build_workflow


@pytest.fixture(scope="module")
def router():
    return Router.fit(load_corpus())


@pytest.mark.parametrize(
    "text,target,method,reason,expected",
    [
        ("new card courier says rto", 80, "pooled", "singleton", ("card_delivery",)),
        (
            "sent cash to mate still waiting",
            80,
            "per_queue",
            "multiple_queues",
            ("cash_machine", "transfer_trace"),
        ),
        ("e-stmt link blank again", 80, "pooled", "no_vocabulary", ()),
        (
            "e-stmt link blank again",
            80,
            "per_queue",
            "no_vocabulary",
            ("statements", "transfer_trace"),
        ),
        ("for", 1, "pooled", "empty_set", ()),
        ("withdrawal", 99, "per_queue", "multiple_queues", QUEUES),
    ],
)
def test_routes_specific_examples(router, text, target, method, reason, expected):
    graph = build_workflow(router, Policy(method=method, target=target))
    d = graph.invoke({"message": Message(text=text)})["decision"]
    assert d.reason == reason and d.candidates == expected
    assert d.action == ("suggest" if reason == "singleton" else "review")
    assert d.queue == (expected[0] if reason == "singleton" else None)
    assert sum(d.probabilities.values()) == pytest.approx(1.0)


def test_zero_vocabulary_cannot_be_sent_even_when_one_queue_qualifies(router, monkeypatch):
    # Force only one label to clear the bar for a featureless ticket.
    thresholds = router.thresholds(Policy())
    for i, q in enumerate(QUEUES):
        thresholds[q] = thresholds[q].model_copy(update={"score": 1.0 if i == 0 else 0.0})
    monkeypatch.setattr(router, "thresholds", lambda _: thresholds)
    decision = build_workflow(router, Policy()).invoke({"message": Message(text="øøø")})["decision"]
    assert decision.candidates == (QUEUES[0],)
    assert (decision.action, decision.reason, decision.queue) == ("review", "no_vocabulary", None)


def test_no_suggestion_denominator_is_undefined():
    assert metrics([])["accuracy_when_suggested"] is None


def test_benchmark_counts_and_subgroups(router):
    report = evaluate(load_corpus(), router, 80)
    assert report["target_percent"] == 80
    expect = {
        ("pooled", "branch"): (18, 18, 20, 0, 2),
        ("pooled", "mobile"): (17, 16, 18, 2, 3),
        ("per_queue", "branch"): (18, 19, 18, 2, 1),
        ("per_queue", "mobile"): (17, 18, 7, 13, 0),
    }
    for (method, channel), expected in expect.items():
        result = report["policies"][method]["channels"][channel]
        m = result["overall"]
        assert (
            tuple(
                m[k]
                for k in (
                    "top_one_correct",
                    "set_covered",
                    "suggested",
                    "reviewed",
                    "wrong_suggestions",
                )
            )
            == expected
        )
        assert (m["tickets"], sum(s["tickets"] for s in result["by_queue"].values())) == (20, 20)
        for key in ("suggested", "set_covered", "wrong_suggestions", "candidate_slots"):
            assert m[key] == sum(row[key] for row in result["by_queue"].values())
        assert m["accuracy_when_suggested"] == pytest.approx(
            1 - m["wrong_suggestions"] / m["suggested"]
        )
