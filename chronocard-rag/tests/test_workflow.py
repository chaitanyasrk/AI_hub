from datetime import timedelta

import pytest
from pydantic import TypeAdapter, ValidationError

from chronocard.benchmark import Case
from chronocard.ledger import Question, fixture, instant, load_ledger
from chronocard.workflow import build_workflow

CASES = TypeAdapter(tuple[Case, ...]).validate_json(fixture("cases.json"))


@pytest.fixture(scope="module")
def graph():
    return build_workflow(load_ledger())


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.id)
def test_labeled_queries_and_exact_source_quotes(graph, case):
    answer = graph.invoke({"request": case.request})["answer"]
    assert answer.request == case.request and answer.text
    assert (answer.status, answer.edition) == (case.status, case.edition)
    if answer.edition:
        (edition,) = (e for e in load_ledger().editions if e.id == answer.edition)
        assert edition.published == answer.published <= case.request.as_of
        assert edition.line == case.request.line
    if case.passage is None:
        assert answer.passage is None
    else:
        assert answer.passage.id == case.passage
        assert answer.passage in edition.passages
        assert answer.passage.covers(case.request.event)
        assert case.passage in answer.passage.text
        assert answer.passage.text in answer.text
        assert f"[{answer.edition}/{case.passage}]" in answer.text


def test_clarify_names_matching_topics(graph):
    answer = graph.invoke({"request": next(c.request for c in CASES if c.id == "AMBIGUOUS")})[
        "answer"
    ]
    assert answer.topics == ("LABEL-CARD", "TOTE-TAG")
    assert answer.edition is answer.passage is answer.published is None


def test_unknown_mode_is_rejected():
    with pytest.raises(ValidationError):
        build_workflow(load_ledger(), "typo")


def test_input_edition_order_does_not_change_the_answer():
    ledger = load_ledger()
    shuffled = ledger.model_copy(update={"editions": tuple(reversed(ledger.editions))})
    answer = build_workflow(shuffled).invoke({"request": CASES[1].request})["answer"]
    assert (answer.edition, answer.passage.id) == ("LC-R2", "LC-14")


def test_independent_two_clock_boundary_grid(graph):
    # Use the written release history independently of the fixture selection code.
    first = instant("2026-12-01T00:00:00Z")
    backdate = instant("2026-12-12T00:00:00Z")
    correction = instant("2026-12-16T00:00:00Z")
    early = instant("2026-12-10T08:00:00Z")
    late = instant("2026-12-10T12:00:00Z")
    epsilon = timedelta(microseconds=1)
    for as_of in (
        first - epsilon,
        first,
        backdate - epsilon,
        backdate,
        correction - epsilon,
        correction,
    ):
        for event in (first - epsilon, first, early - epsilon, early, late - epsilon, late):
            request = Question(question="Label roll?", line="PACK-1", event=event, as_of=as_of)
            got = graph.invoke({"request": request})["answer"]
            if as_of < first:
                expected = ("no_publication", None, None)
            else:
                ed = "LC-R1" if as_of < backdate else ("LC-R2" if as_of < correction else "LC-R3")
                if event < first:
                    expected = ("no_period", ed, None)
                else:
                    new = (ed == "LC-R2" and event >= early) or (ed == "LC-R3" and event >= late)
                    expected = ("cited", ed, "LC-14" if new else "LC-11")
            assert (got.status, got.edition, got.passage.id if got.passage else None) == expected
