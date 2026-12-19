import json

import numpy as np
import pytest
from pydantic import ValidationError

from shelfsignal.memory import Snapshot
from shelfsignal.models import Event, Ledger, Scan, Settings, fixture

CUE = ("MINT", "OAK", "STAR")


@pytest.fixture(scope="module")
def ledger():
    return Ledger.model_validate_json(fixture("ledger.json"))


def test_single_association_and_permutation(ledger):
    snap = Snapshot(ledger, Settings(at=1))
    expected = snap.encode(CUE)
    assert np.array_equal(snap.matrix, np.outer(expected, snap.values[snap.shelves.index("A1")]))
    assert snap.predict(CUE)["score"] == 1
    assert not np.array_equal(expected, snap.encode(("OAK", "MINT", "STAR")))
    np.testing.assert_array_equal(expected[:32], snap.tokens["MINT"])


@pytest.mark.parametrize("width", [4, 8, 32, 128])
def test_incremental_edits_equal_a_clean_rebuild(ledger, width):
    settings = Settings(width=width, at=40)
    rng = np.random.default_rng(923)
    cues = [e.cue for e in ledger.events[:5]]
    events = []
    latest = {}
    for revision in range(1, 41):
        cue = cues[int(rng.integers(0, len(cues)))]
        shelf = (*ledger.shelves, None)[int(rng.integers(0, len(ledger.shelves) + 1))]
        event = Event(site="CEDAR", revision=revision, cue=cue, shelf=shelf)
        events.append(event)
        latest[cue] = event
    original = ledger.model_copy(update={"events": tuple(events)})
    active = tuple(e for e in latest.values() if e.shelf is not None)
    compact = ledger.model_copy(update={"events": active})
    np.testing.assert_array_equal(
        Snapshot(original, settings).matrix, Snapshot(compact, settings).matrix
    )


def test_removal_cancels_a_write_exactly(ledger):
    event = ledger.events[0]
    released = event.model_copy(update={"shelf": None, "revision": 2})
    log = ledger.model_copy(update={"events": (released, event)})
    edit = Snapshot(log, Settings(at=2))
    assert not edit.matrix.any()
    assert not edit.predict(CUE)["qualified"]
    append = Snapshot(log, Settings(at=2, policy="append"))
    assert append.predict(CUE)["candidate"] == "A1"
    assert append.latest[CUE].shelf is None


def test_replay_order_retries_and_site_filter(ledger):
    events = (*reversed(ledger.events), ledger.events[0])
    shuffled = Ledger.model_validate(
        ledger.model_dump()
        | {
            "events": events,
            "tokens": tuple(reversed(ledger.tokens)),
            "shelves": tuple(reversed(ledger.shelves)),
        }
    )
    np.testing.assert_array_equal(
        Snapshot(ledger, Settings()).matrix, Snapshot(shuffled, Settings()).matrix
    )
    assert Snapshot(shuffled, Settings(site="BIRCH", at=16)).latest[CUE].shelf == "D4"


@pytest.mark.parametrize(
    "change",
    [
        {"tokens": ["ONLY", "ONLY"]},
        {"shelves": ["A1", "A1"]},
        {"shelves": ["X1", "X2"]},
        {"tokens": ["REED"]},
        {"tokens": []},
        {"shelves": ["A1"]},
    ],
)
def test_invalid_vocabulary(change):
    with pytest.raises(ValidationError):
        Ledger.model_validate(json.loads(fixture("ledger.json")) | change)


def test_conflicting_replay_is_rejected(ledger):
    bad = ledger.events[0].model_copy(update={"shelf": "C3"})
    with pytest.raises(ValidationError, match="Conflicting event"):
        Ledger.model_validate(ledger.model_dump() | {"events": (*ledger.events, bad)})


@pytest.mark.parametrize(
    "changes",
    [{"width": 3}, {"width": 129}, {"seed": -1}, {"seed": True}, {"at": -1}, {"policy": "other"}],
)
def test_invalid_settings(changes):
    with pytest.raises(ValidationError):
        Settings.model_validate(changes)


@pytest.mark.parametrize(
    "cue", [["MINT", "OAK"], ["MINT", "OAK", "STAR", "RING"], ["mint", "OAK", "STAR"]]
)
def test_invalid_scan(cue):
    with pytest.raises(ValidationError):
        Scan(cue=cue)
