from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import numpy as np
import pytest
from pydantic import ValidationError

from branchreplay.corpus import SLICES, Corpus, load
from branchreplay.model import EPOCHS, identical, probabilities, train, withdraw


@pytest.fixture(scope="module")
def corpus():
    return load()


@pytest.fixture(scope="module")
def before(corpus):
    return train(corpus)


def reference(corpus, ids):
    return train(
        corpus.model_copy(update={"tuning": tuple(r for r in corpus.tuning if r.id not in ids)})
    )


@pytest.mark.parametrize("row_id", [r.id for r in load().tuning])
def test_every_single_withdrawal_against_fresh_training(row_id, corpus, before):
    removed = next(r for r in corpus.tuning if r.id == row_id)
    ids = frozenset([row_id])
    result = withdraw(before, ids)
    assert result.starts == {removed.shard: removed.slice}
    assert result.updates == EPOCHS * sum(
        r.shard == removed.shard and r.slice >= removed.slice and r.id != row_id
        for r in corpus.tuning
    )
    assert identical(result.model, reference(corpus, ids))
    assert result.model.withdrawn == ids
    assert all(r.id != row_id for r in result.model.rows)
    for shard, (old, new) in enumerate(zip(before.histories, result.model.histories, strict=True)):
        if shard != removed.shard:
            assert new is old
        else:
            assert all(new[i] is old[i] for i in range(removed.slice + 1))


def test_retried_overlapping_batches_and_atomic_validation(before, corpus):
    first = frozenset(["T132", "T110", "T201"])
    second = frozenset(["T132", "T100", "T220"])
    a = withdraw(before, first)
    retry = withdraw(a.model, first)
    assert retry.updates == 0 and retry.starts == {}
    b = withdraw(retry.model, second)
    assert b.starts == {1: 0, 2: 2}
    assert b.model.withdrawn == first | second
    assert identical(b.model, reference(corpus, first | second))
    with pytest.raises(ValueError, match="unknown tuning IDs: MISSING"):
        withdraw(b.model, frozenset(["T000", "MISSING"]))
    assert "T000" in {r.id for r in b.model.rows}
    assert before.withdrawn == frozenset()


def test_empty_shards_keep_base_and_remove_old_checkpoints(before, corpus):
    fix = withdraw(before, frozenset(r.id for r in corpus.tuning))
    assert fix.updates == 0 and not fix.model.rows
    for history in fix.model.histories:
        assert len(history) == SLICES + 1
        assert all(x is history[0] for x in history)
        assert not history[0].flags.writeable
    assert identical(fix.model, reference(corpus, fix.model.withdrawn))


def test_order_of_tuning_rows_does_not_change_training(corpus, before):
    assert identical(before, train(corpus.model_copy(update={"tuning": corpus.tuning[::-1]})))


def test_checkpoint_comparison_detects_an_altered_interior_checkpoint(before):
    copy = list(before.histories)
    history = list(copy[1])
    history[2] = history[2] + 0.01
    copy[1] = tuple(history)
    altered = replace(before, histories=tuple(copy))
    np.testing.assert_array_equal(before.scores(["leafprint"]), altered.scores(["leafprint"]))
    assert not identical(altered, before)


def test_concurrent_replays_preserve_baseline(before, corpus):
    batches = [frozenset(["T000"]), frozenset(["MIS-1", "MIS-6"])]
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda ids: withdraw(before, ids), batches))
    for ids, result in zip(batches, results, strict=True):
        assert identical(result.model, reference(corpus, ids))
    assert identical(before, train(corpus))


def test_stable_softmax_and_normalization():
    probs = probabilities(np.array([[10000.0, 10001.0, 10002.0], [-10000.0, -10000.0, -10000.0]]))
    np.testing.assert_allclose(probs.sum(axis=1), [1, 1])
    np.testing.assert_allclose(probs[1], [1 / 3] * 3)


@pytest.mark.parametrize(
    "fault,match",
    [
        ("duplicate_id", "duplicate tuning"),
        ("duplicate_probe", "distinct and held out"),
        ("training_overlap", "distinct and held out"),
        ("seed_overlap", "distinct and held out"),
        ("seed_class", "all three queues"),
        ("bad_shard", "less than"),
        ("bad_slice", "greater than"),
        ("bad_id", "pattern"),
        ("blank_text", "at least"),
        ("invalid_queue", "Input should be"),
        ("extra", "Extra inputs"),
        ("bool_slice", "valid integer"),
    ],
)
def test_corpus_rejects_inconsistent_inputs(corpus, fault, match):
    data = corpus.model_dump(mode="json")
    row = data["tuning"][0]
    if fault == "duplicate_id":
        data["tuning"].append(row)
    elif fault == "duplicate_probe":
        data["probes"].append(data["probes"][0])
    elif fault in ("training_overlap", "seed_overlap"):
        src = row if fault == "training_overlap" else data["seed"][0]
        data["probes"][0]["text"] = src["text"].upper()
    elif fault == "seed_class":
        data["seed"] = [r for r in data["seed"] if r["queue"] != "CARDS"]
    else:
        key, value = {
            "bad_shard": ("shard", 3),
            "bad_slice": ("slice", -1),
            "bad_id": ("id", "@"),
            "blank_text": ("text", "   "),
            "invalid_queue": ("queue", "OTHER"),
            "extra": ("x", 0),
            "bool_slice": ("slice", True),
        }[fault]
        row[key] = value
    with pytest.raises(ValidationError, match=match):
        Corpus.model_validate(data)
