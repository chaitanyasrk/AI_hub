from concurrent.futures import ThreadPoolExecutor

import pytest
from pydantic import TypeAdapter, ValidationError

from quoterecall.domain import Answer, Event, Scope, fixture
from quoterecall.ledger import ingest, recall


def demo():
    return TypeAdapter(list[Event]).validate_json(fixture("events.json"))


def scope(at=10, **changes):
    return Scope.model_validate(
        {"tenant": "NORTH", "quote": "Q-47", "line": "CORE", "at": at} | changes
    )


def test_out_of_order_and_repeat_after_reopen(tmp_path):
    db = tmp_path / "memory ?#.sqlite"
    events = demo()
    assert ingest(db, list(reversed(events))) == len(events)
    assert ingest(db, events) == 0
    assert recall(db, scope(0), "unit_price_cents") == Answer(
        status="no_confirmation", term="unit_price_cents"
    )
    for at, status, value, revision in [
        (2, "confirmed", 12500, 1),
        (5, "confirmed", 11900, 5),
        (8, "withdrawn", None, 7),
        (10, "confirmed", 11650, 10),
    ]:
        actual = recall(db, scope(at), "unit_price_cents")
        assert (actual.status, actual.value, actual.revision) == (status, value, revision)
    assert recall(db, scope(line="ADD"), "unit_price_cents").value == 4200
    assert recall(db, scope(tenant="SOUTH"), "unit_price_cents").value == 7000
    assert recall(db, scope(quote="Q-48"), "unit_price_cents").value == 10200
    assert recall(db, scope(line="ADD"), "discount_bps").status == "no_confirmation"


def test_roll_back_batch_on_conflicting_replay(tmp_path):
    db = tmp_path / "memory.db"
    first, proposal, *_ = demo()
    assert ingest(db, [first]) == 1
    conflict = first.model_copy(update={"thread": "OTHER"})
    with pytest.raises(ValueError, match="revision 1"):
        ingest(db, [proposal, conflict])
    assert recall(db, scope(2), "unit_price_cents", include_proposals=True).value == 12500
    assert ingest(db, [proposal]) == 1


def test_concurrent_delivery_is_idempotent(tmp_path):
    db = tmp_path / "memory.db"
    batch = demo()
    with ThreadPoolExecutor(max_workers=4) as pool:
        counts = list(pool.map(lambda _: ingest(db, batch), range(4)))
    assert sorted(counts) == [0, 0, 0, len(batch)]


@pytest.mark.parametrize(
    "change",
    [
        {"value": None},
        {"action": "withdrawn", "value": 10},
        {"term": "discount_bps", "value": 10001},
        {"term": "quantity", "value": 0},
        {"revision": 0},
        {"revision": 2**63},
        {"value": True},
        {"value": -1},
        {"value": 1.5},
        {"value": "100"},
        {"tenant": "bad id"},
        {"term": "unknown"},
        {"unexpected": "extra"},
    ],
)
def test_invalid_source_event(change):
    raw = demo()[0].model_dump()
    with pytest.raises(ValidationError):
        Event.model_validate(raw | change)


@pytest.mark.parametrize(
    "term,value",
    [("unit_price_cents", 0), ("discount_bps", 0), ("discount_bps", 10000), ("quantity", 1)],
)
def test_valid_boundary_values(term, value):
    event = Event.model_validate(demo()[0].model_dump() | {"term": term, "value": value})
    assert event.value == value


def test_one_revision_can_confirm_multiple_terms(tmp_path):
    db = tmp_path / "memory.db"
    price = demo()[0]
    seats = price.model_copy(update={"term": "quantity", "value": 25})
    assert ingest(db, [price, seats]) == 2
    assert recall(db, scope(1), "quantity").value == 25
    assert recall(db, scope(1), "unit_price_cents").value == 12500
