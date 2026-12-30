import pytest

from cellledger.evaluation import cases, evaluate
from cellledger.search import LabelIndex
from cellledger.sheet import Book, Sheet
from cellledger.workflow import build_graph


def ask(graph, question, view="both"):
    return graph.invoke({"question": question, "view": view})["result"]


@pytest.mark.parametrize("case", cases(), ids=lambda case: case["id"])
def test_full_index_matches_labeled_outcome(graph, case):
    answer = ask(graph, case["question"])
    assert (answer["status"], answer.get("desk"), answer.get("evidence", {}).get("cell")) == (
        case["status"],
        case.get("desk"),
        case.get("cell"),
    )


def test_ablation_keeps_query_and_cells_fixed(graph):
    query = "Lakeview Central needs cheque images at the counter"
    assert ask(graph, query, "leaves") == {"status": "ambiguous", "cells": ["C3", "E3", "C5", "E5"]}
    assert ask(graph, query, "row_parents")["cells"] == ["C5", "E5"]
    assert ask(graph, query, "column_parents")["cells"] == ["E3", "E5"]
    assert ask(graph, query) == {
        "status": "routed",
        "desk": "Cedar desk",
        "evidence": {"sheet": "ArchiveRouting", "cell": "E5", "headers": ["A5", "B5", "E1", "E2"]},
    }


def test_blank_cites_header_anchor_and_empty_physical_cell(graph):
    assert ask(graph, "Lakeview Orchard statement copies by post") == {
        "status": "unpublished",
        "evidence": {"sheet": "ArchiveRouting", "cell": "D6", "headers": ["A5", "B6", "C1", "D2"]},
    }


def test_district_collision_can_produce_a_false_route(graph):
    query = "Northbank Orchard requests deposit slips at the imaging desk."
    assert ask(graph, query, "column_parents")["desk"] == "Iris desk"
    assert ask(graph, query) == {"status": "unlisted"}


def test_clarification_names_fields_and_collisions(graph):
    assert ask(graph, "Northbank Central cheque images and statements") == {
        "status": "clarify",
        "fields": {"record": ["Cheque images", "Statement copies"], "channel": []},
    }
    assert len(ask(graph, "")["fields"]) == 4


def test_data_change_is_visible_with_same_citation(raw):
    raw["cells"][4][4] = "Indigo desk"
    modified = build_graph(Sheet.parse(Book.model_validate(raw)))
    result = ask(modified, "Lakeview Central cheque counter")
    assert (result["desk"], result["evidence"]["cell"]) == ("Indigo desk", "E5")


def test_same_text_in_distinct_cells_is_still_ambiguous(raw):
    raw["cells"][4][2] = raw["cells"][4][4]
    result = ask(
        build_graph(Sheet.parse(Book.model_validate(raw))),
        "Lakeview Central cheque counter",
        "row_parents",
    )
    assert result == {"status": "ambiguous", "cells": ["C5", "E5"]}


def test_alias_collision_stays_visible():
    index = LabelIndex({"Lakeview": ["harbor"], "Northbank": ["harbor"]})
    assert index.match(["harbor"]) == ["Lakeview", "Northbank"]


def test_punctuation_only_header_is_rejected():
    with pytest.raises(ValueError, match="one word"):
        LabelIndex({"---": []})


def test_long_question_fails_before_matching(graph):
    with pytest.raises(ValueError, match="400"):
        ask(graph, "x" * 401)


def test_benchmark_counts_errors_and_wrong_routes(graph):
    reports = evaluate(graph, cases())
    assert {view: (r["correct"], r["wrong_routes"], r["total"]) for view, r in reports.items()} == {
        "leaves": (8, 1, 32),
        "row_parents": (13, 0, 32),
        "column_parents": (17, 1, 32),
        "both": (32, 0, 32),
    }
