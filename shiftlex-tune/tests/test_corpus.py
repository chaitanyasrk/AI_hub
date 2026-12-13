import json

import pytest
from pydantic import ValidationError

from shiftlex.corpus import Corpus, load_corpus


@pytest.fixture
def orders():
    return load_corpus().model_dump()


def test_fixture_is_balanced_and_partitioned(orders):
    book = Corpus.model_validate(orders)
    for split, size in [
        ("source_train", 18),
        ("target_tune", 12),
        ("source_eval", 12),
        ("target_eval", 12),
    ]:
        group = book.rows(split)
        assert len(group) == size
        assert len({sum(row.queue == q for row in group) for q in ("label", "seal", "count")}) == 1
    ids = [row.id for row in book.root]
    assert len(ids) == len(set(ids)) == 54


def test_file_and_input_order_do_not_change_fit_order(tmp_path, orders):
    path = tmp_path / "corpus.json"
    path.write_text(json.dumps(orders[::-1]))
    assert load_corpus(path).rows("target_tune") == load_corpus().rows("target_tune")


def test_normalized_note_leakage_is_rejected(orders):
    orders[-1]["note"] = orders[0]["note"].upper() + "!"
    with pytest.raises(ValidationError, match="Repeated normalized"):
        Corpus.model_validate(orders)


@pytest.mark.parametrize(
    "changes,expected",
    [
        ({"id": "WO-001"}, "IDs"),
        ({"queue": "glass"}, "literal"),
        ({"note": " "}, "at least"),
        ({"note": "???"}, "token"),
        ({"split": "validate"}, "literal"),
        ({"weight": 0.7}, "Extra"),
    ],
)
def test_invalid_rows(orders, changes, expected):
    orders[-1].update(changes)
    with pytest.raises(ValidationError, match=expected):
        Corpus.model_validate(orders)


def test_evaluation_cannot_silently_omit_a_queue(orders):
    rows = [r for r in orders if (r["split"], r["queue"]) != ("target_eval", "seal")]
    with pytest.raises(ValidationError, match="Missing queue in target_eval"):
        Corpus.model_validate(rows)
