from datetime import UTC, datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from chronocard.ledger import Edition, Ledger, Passage, Question, Topic, instant, load_ledger

BASE = load_ledger().model_dump(mode="json")
E = BASE["editions"][1]
P, Q = E["passages"]


@pytest.mark.parametrize("value", ["2026-12-21", "2026-12-21T09:00:00", 0, "yesterday"])
def test_requires_an_explicit_offset(value):
    with pytest.raises(ValueError):
        instant(value)


def test_offset_represents_an_instant():
    offset = timezone(timedelta(hours=5, minutes=30))
    aware = datetime(2026, 12, 21, 9, tzinfo=offset)
    assert instant(aware) == instant("2026-12-21T03:30:00Z") == aware.astimezone(UTC)


@pytest.mark.parametrize(
    "patch",
    [
        {"start": Q["start"], "end": Q["start"]},
        {"start": Q["start"], "end": P["start"]},
        {"text": "    "},
        {"id": "bad id"},
    ],
)
def test_invalid_passage(patch):
    with pytest.raises(ValidationError):
        Passage.model_validate(P | patch)


@pytest.mark.parametrize(
    "passages",
    [
        [P, P],
        [Q, P],
        [dict(P, end="2026-12-11T00:00:00Z"), Q],
        [dict(P, end=None), Q],
    ],
)
def test_edition_rejects_duplicate_ids_overlaps_and_disorder(passages):
    with pytest.raises(ValidationError):
        Edition.model_validate(E | {"passages": passages})


@pytest.mark.parametrize(
    "patch",
    [
        {"topics": BASE["topics"] * 2},
        {"editions": [E, dict(E, line="PACK-9")]},
        {"editions": [E, dict(E, id="ANOTHER", published="2026-12-12T05:30:00+05:30")]},
        {"editions": [dict(E, topic="UNKNOWN")]},
    ],
)
def test_ledger_rejects_ambiguous_editions_and_dangling_topics(patch):
    with pytest.raises(ValidationError):
        Ledger.model_validate(BASE | patch)


def test_empty_normalized_alias_rejected():
    with pytest.raises(ValidationError, match="empty topic alias"):
        Topic(id="LABEL", aliases=("---",))


def test_future_event_with_known_schedule_is_valid_input():
    question = Question(line="PACK-1", question="  cart bay  ", event=Q["start"], as_of=P["start"])
    assert question.question == "cart bay"
    assert question.event > question.as_of
