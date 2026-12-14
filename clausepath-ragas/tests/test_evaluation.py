import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from clausepath.catalog import Card, Case, Catalog, CrossReference, Suite
from clausepath.evaluation import run_benchmark


def test_all_per_case_scores_match_the_ragas_reference_run(book, suite):
    golden = json.loads((Path(__file__).parent / "data/ragas-0.4.4.json").read_bytes())
    assert golden["ragas"] == "0.4.4"
    report = run_benchmark(book, suite, golden["limit"])
    got = {
        mode: {row["case"]: {k: row[k] for k in ("precision", "recall")} for row in group["cases"]}
        for mode, group in report["modes"].items()
    }
    assert got == golden["scores"]
    assert {mode: g["exact_answerable"] for mode, g in report["modes"].items()} == {
        "flat": 3,
        "all-links": 3,
        "matched-links": 11,
    }
    assert all(g["correct_abstentions"] == 2 for g in report["modes"].values())


def test_empty_retrieval_and_false_positives_remain_visible(book):
    suite = Suite(
        cases=(
            Case(id="Q1", question="unrelated", reference=("STMT",)),
            Case(id="Q2", question="statement reprint", reference=()),
        )
    )
    r = run_benchmark(book, suite, 1)["modes"]["flat"]
    assert r["precision"] == r["recall"] == r["exact_answerable"] == r["correct_abstentions"] == 0
    assert r["cases"][0]["precision"] is None
    assert r["cases"][0]["recall"] == 0
    assert r["cases"][1]["precision"] == 0
    assert r["cases"][1]["recall"] is None


def test_duplicate_catalog_id(book):
    with pytest.raises(ValidationError, match="Duplicate policy"):
        Catalog(cards=book.cards + (book.cards[0],))


@pytest.mark.parametrize("targets", [["MISSING"], ["A"], ["B", "B"]])
def test_invalid_edges(targets):
    base = Card(
        id="A",
        title="Main",
        body="Procedure",
        links=tuple(CrossReference(target=t, cues=("x",)) for t in targets),
    )
    with pytest.raises(ValidationError, match="Invalid cross-reference"):
        Catalog(cards=(base, Card(id="B", title="Annex", body="Exception")))


@pytest.mark.parametrize(
    "ids,refs,reason",
    [
        (["Q", "Q"], [["STMT"], ["CARD"]], "Duplicate case"),
        (["Q"], [[]], "answerable case"),
        (["Q"], [["UNKNOWN"]], "reference IDs"),
        (["Q"], [["STMT", "STMT"]], "reference IDs"),
    ],
)
def test_invalid_gold_data(book, ids, refs, reason):
    suite = Suite(
        cases=tuple(
            Case(id=i, question="Question", reference=r) for i, r in zip(ids, refs, strict=True)
        )
    )
    with pytest.raises(ValueError, match=reason):
        suite.check(book)
