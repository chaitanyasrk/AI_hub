import json

import pytest
from pydantic import ValidationError

from cellledger.sheet import Book, Sheet, column_name, load_sheet, parent_headers


@pytest.mark.parametrize(
    "index,letters", [(1, "A"), (26, "Z"), (27, "AA"), (52, "AZ"), (703, "AAA")]
)
def test_a1_columns(index, letters):
    assert column_name(index) == letters


def test_no_column_zero():
    with pytest.raises(ValueError, match="start at one"):
        column_name(0)


def test_disjoint_ranges_and_singletons():
    assert parent_headers(["A", None, "B", "C", None], [(6, 7), (3, 4)]) == [
        ("A", 3),
        ("A", 3),
        ("B", 5),
        ("C", 6),
        ("C", 6),
    ]


@pytest.mark.parametrize(
    "values,spans",
    [
        (["A", None], [(3, 3)]),
        (["A", None], [(4, 3)]),
        (["A", None], [(3, 5)]),
        ([None, None], [(3, 4)]),
        (["A", "B"], [(3, 4)]),
        (["A", None], [(3, 4), (3, 4)]),
        (["A", None, None], [(3, 4), (4, 5)]),
        (["A", None], []),
    ],
)
def test_invalid_spans(values, spans):
    with pytest.raises(ValueError):
        parent_headers(values, spans)


@pytest.mark.parametrize(
    "mutation,message",
    [
        (lambda x: x["cells"].pop(0), "merged header needs one anchor"),
        (lambda x: x["cells"][0].pop(), "rectangular"),
        (lambda x: x["cells"].__setitem__(0, [None, None]), "rectangular"),
        (lambda x: x["cells"][3].__setitem__(1, "Central"), "unique parent/leaf"),
        (lambda x: x["cells"][1].__setitem__(3, None), "needs a leaf"),
        (lambda x: x["aliases"]["district"].update({"Ghost": []}), "absent district"),
    ],
)
def test_reject_broken_worksheets(raw, mutation, message):
    mutation(raw)
    with pytest.raises(ValueError, match=message):
        Sheet.parse(Book.model_validate(raw))


def test_require_integer_ranges(raw):
    raw["column_spans"][0][0] = "3"
    with pytest.raises(ValidationError):
        Book.model_validate(raw)


def test_unmerged_singleton_headers_and_blank_data(tmp_path):
    path = tmp_path / "routing.json"
    sheet = {
        "sheet": "FileRoom",
        "row_spans": [],
        "column_spans": [],
        "cells": [[None, None, "Cards"], ["District", "Branch", "Intake"], ["East", "Bay", None]],
    }
    path.write_text(json.dumps(sheet))
    (only,) = load_sheet(path).documents
    assert only.page_content == ""
    assert only.metadata == {
        "district": "East",
        "branch": "Bay",
        "record": "Cards",
        "channel": "Intake",
        "cell": "C3",
        "headers": ["A3", "B3", "C1", "C2"],
    }


def test_both_headers_link_back_to_real_anchor_cells(raw):
    for doc in Sheet.parse(Book.model_validate(raw)).documents:
        expected = [doc.metadata[k] for k in ("district", "branch", "record", "channel")]
        cited = [
            raw["cells"][int(ref[1:]) - 1][ord(ref[0]) - ord("A")]
            for ref in doc.metadata["headers"]
        ]
        assert cited == expected
