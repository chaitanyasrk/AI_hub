import pytest

from clausepath.catalog import Card, Catalog, CrossReference
from clausepath.retrieval import build_graph, matches, tokens


@pytest.mark.parametrize(
    "question,cue,expected",
    [
        ("couriered by mail", "courier", False),
        ("By post, please.", "by post", True),
        ("by ordinary post", "by post", False),
        ("Postal delivery", "!!!", False),
        ("", "by post", False),
    ],
)
def test_whole_phrase_cues(question, cue, expected):
    assert matches(tokens(question), cue) is expected


@pytest.mark.parametrize(
    "mode,limit,expected",
    [
        ("flat", 3, ["STMT"]),
        ("matched-links", 3, ["STMT", "ANN-A", "ANN-B"]),
        ("matched-links", 1, ["STMT"]),
        ("matched-links", 2, ["STMT", "ANN-A"]),
        ("all-links", 3, ["STMT", "ANN-A", "ANN-B"]),
    ],
)
def test_budget_and_statement_annexes(graph, mode, limit, expected):
    result = graph.invoke(
        {"question": "statement reprint in large print by post", "mode": mode, "limit": limit}
    )
    assert result["ids"] == expected


def test_unique_second_annex_selected_even_with_budget_of_two(graph):
    r = graph.invoke({"question": "statement reprint by post", "mode": "matched-links", "limit": 2})
    assert r["ids"] == ["STMT", "ANN-B"]


@pytest.mark.parametrize("question", ["", "and by the", "insolvency proceedings"])
def test_no_seed_returns_empty(graph, question):
    assert graph.invoke({"question": question, "mode": "all-links", "limit": 3})["ids"] == []


def test_equal_lexical_scores_and_backlinks_are_stable():
    a = Card(
        id="A", title="parcel", body="visit", links=(CrossReference(target="B", cues=("visit",)),)
    )
    b = Card(
        id="B", title="parcel", body="visit", links=(CrossReference(target="C", cues=("visit",)),)
    )
    c = Card(id="C", title="elsewhere", body="elsewhere")
    g = build_graph(Catalog(cards=(c, b, a)))
    q = {"question": "parcel visit", "limit": 3}
    assert g.invoke({**q, "mode": "flat"})["ids"] == ["A", "B"]
    assert g.invoke({**q, "mode": "matched-links"})["ids"] == ["A", "B"]


@pytest.mark.parametrize("mode,limit", [("other", 2), ("flat", 0), ("matched-links", 21)])
def test_invalid_configuration(graph, mode, limit):
    with pytest.raises(ValueError, match="Unknown mode or evidence limit"):
        graph.invoke({"question": "card", "mode": mode, "limit": limit})
