import pytest
from pydantic import ValidationError

from visitbind.benchmark import sessions
from visitbind.ledger import Draft, Fact, Session, replay, transcript

BASE = {"day": "2026-12-23"}
BOOK = {"id": "B1", "visit": "A", "kind": "book", "slot": "09:00"}
OFFER = {"id": "O1", "visit": "A", "kind": "offer", "slot": "10:00"}
CONFIRM = {"id": "R1", "visit": "A", "kind": "confirm", "offer": "O1"}
CANCEL = {"id": "C1", "visit": "A", "kind": "cancel"}


@pytest.mark.parametrize(
    "events,reason",
    [
        ([BOOK, BOOK], "duplicate event"),
        ([BOOK, dict(BOOK, id="B2")], "already exists"),
        ([OFFER], "no active booking"),
        ([BOOK, CANCEL, OFFER], "no active booking"),
        ([BOOK, CONFIRM], "current offer"),
        ([BOOK, OFFER, dict(CONFIRM, offer="BAD")], "current offer"),
        ([BOOK, OFFER, dict(OFFER, id="O2"), CONFIRM], "current offer"),
        ([BOOK, dict(BOOK, visit="B", id="B2"), OFFER, dict(CONFIRM, visit="B")], "current offer"),
        ([BOOK, OFFER, CONFIRM, dict(CONFIRM, id="R2")], "current offer"),
    ],
)
def test_unreplayable_events(events, reason):
    with pytest.raises(ValueError, match=reason):
        replay(Session.model_validate(BASE | {"events": events}))


@pytest.mark.parametrize(
    "changes",
    [{"slot": "24:00"}, {"slot": "9:00"}, {"id": "b1"}, {"kind": "ping"}, {"extra": True}],
)
def test_invalid_event_schema(changes):
    with pytest.raises(ValidationError):
        Session.model_validate(BASE | {"events": [BOOK | changes]})


def test_times_and_cancellations_have_distinct_shapes():
    for status, time in [("cancelled", "10:00"), ("offered", None), ("booked", None)]:
        with pytest.raises(ValidationError, match="null slot"):
            Fact(visit="A", source="B1", status=status, slot=time)


def test_receipt_ids_and_independent_visits():
    session = sessions()["two-visits"]
    answer = replay(session)
    assert [(f.visit, f.status, f.slot, f.source) for f in answer.facts] == [
        ("A", "booked", "10:00", "R1"),
        ("B", "booked", "11:00", "B2"),
        ("B", "offered", "14:30", "O2"),
    ]
    text = transcript(session)
    assert "[O2] Offering 14:30 for B." in text and "[R1] Confirmed offer O1 for A." in text


def test_replay_supersession_and_withdrawal():
    notices = [("withdrawn", "C", "08:30", "B3"), ("superseded", "D", "15:00", "R5")]
    for name, visit, slot, source in notices:
        assert replay(sessions()[name]) == Draft(
            facts=(Fact(visit=visit, status="booked", slot=slot, source=source),)
        )
    assert "Withdrew offer O3" in transcript(sessions()["withdrawn"])
    assert "Cancelled E" in transcript(sessions()["cancelled"])
