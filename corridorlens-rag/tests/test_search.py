from dataclasses import replace

import pytest
from pydantic import ValidationError

from corridorlens.campus import Campus, Request, load
from corridorlens.evaluation import cases, supported
from corridorlens.search import Leg, PassageIndex, PlaceIndex


@pytest.fixture(scope="module")
def campus():
    return load()


@pytest.mark.parametrize("case", cases(), ids=lambda c: c["name"])
def test_timetable_answers(case, campus):
    from corridorlens.campus import clock

    index = PassageIndex(campus)
    q = Request.model_validate(case["request"])
    legs = index.route(q.origin, q.destination, q.minute, q.step_free, "timetable")
    if legs is None:
        assert case["arrival"] is None
    else:
        assert supported(index, q, legs)
        assert clock(legs[-1].end if legs else q.minute) == case["arrival"]


@pytest.mark.parametrize(
    "text,expected",
    [
        ("frnt doors", "ENTRY"),
        ("recrods desk", "RECORDS"),
        ("upper landng", "LAND"),
        ("paperwrk collection", "RECORDS"),
        ("teaching studio", "STUDIO"),
        ("coffee counter", "CAFE"),
        ("garden gate", "GARDEN"),
        ("east", "EAST"),
        ("cafe", "CAFE"),
        ("zzzzz", None),
        ("visitor desk", None),
    ],
)
def test_place_variants(campus, text, expected):
    assert PlaceIndex(campus).resolve(text)["id"] == expected


def test_independent_minute_grid(campus):
    # Dynamic program on (place, absolute minute). Waiting consumes one minute.
    # No priority queue, compiled adjacency, or production window helper is used.
    oracle_start, oracle_end = 540, 660
    places = [p.id for p in campus.places]
    index = PassageIndex(campus)
    checked = 0
    for step_free in (True, False):
        for target in places:
            earliest = {}
            for minute in range(oracle_end, oracle_start - 1, -1):
                for place in places:
                    choices = []
                    if place == target:
                        choices.append(minute)
                    waited = earliest.get((place, minute + 1))
                    if waited is not None:
                        choices.append(waited)
                    for notice in campus.notices:
                        if step_free and not notice.step_free:
                            continue
                        if place == notice.origin:
                            neighbor = notice.target
                        elif notice.two_way and place == notice.target:
                            neighbor = notice.origin
                        else:
                            continue
                        finish = minute + notice.minutes
                        if any(
                            all(t in range(w.start, w.end) for t in range(minute, finish))
                            for w in notice.windows
                        ):
                            via = earliest.get((neighbor, finish))
                            if via is not None:
                                choices.append(via)
                    expected = min(choices, default=None)
                    earliest[(place, minute)] = expected
                    legs = index.route(place, target, minute, step_free, "timetable")
                    actual = None if legs is None else (legs[-1].end if legs else minute)
                    assert actual == expected, (place, target, minute, step_free)
                    checked += 1
    assert checked == 19602


def test_directions_preserve_source_order_independence(campus):
    shuffled = campus.model_copy(update={"notices": campus.notices[::-1]})
    a, b = PassageIndex(campus), PassageIndex(shuffled)
    assert a.route("ENTRY", "STUDIO", 600, True, "timetable") == b.route(
        "ENTRY", "STUDIO", 600, True, "timetable"
    )


def test_unknown_place_ids(campus):
    with pytest.raises(ValueError, match="unknown place"):
        PassageIndex(campus).route("NOWHERE", "NOWHERE", 600, False, "timetable")


def test_closed_short_and_parallel_passages(campus):
    original = campus.notices[0]
    closed = original.model_copy(update={"windows": ()})
    too_short = original.model_copy(update={"id": "N21", "minutes": 121})
    better = original.model_copy(update={"id": "N22", "minutes": 1})
    q = ("ENTRY", "EAST", 540, True, "timetable")
    assert (
        PassageIndex(campus.model_copy(update={"notices": (closed, too_short)})).route(*q) is None
    )
    path = PassageIndex(campus.model_copy(update={"notices": (original, better)})).route(*q)
    assert [leg.notice for leg in path] == ["N22"]


@pytest.mark.parametrize(
    "mutate,problem",
    [
        (lambda d: d["notices"].append(d["notices"][0]), "duplicate"),
        (lambda d: d["places"].append(d["places"][0]), "duplicate"),
        (lambda d: d["notices"][0].update(target="ABSENT"), "unknown"),
        (lambda d: d["notices"][0].update(target="ENTRY"), "differ"),
        (lambda d: d["notices"][0].update(windows=[{"start": 2, "end": 2}]), "precede"),
        (
            lambda d: d["notices"][0].update(
                windows=[{"start": 2, "end": 4}, {"start": 4, "end": 6}]
            ),
            "disjoint",
        ),
        (
            lambda d: d["notices"][0].update(
                windows=[{"start": 10, "end": 12}, {"start": 4, "end": 6}]
            ),
            "disjoint",
        ),
        (lambda d: d["notices"][0].update(minutes=True), "integer"),
        (lambda d: d["notices"][0].update(minutes=0), "greater than"),
        (lambda d: d["notices"][0].update(two_way="yes"), "boolean"),
        (lambda d: d["places"][0].update(name="  "), "at least"),
    ],
)
def test_invalid_campus_data(campus, mutate, problem):
    d = campus.model_dump(mode="json")
    mutate(d)
    with pytest.raises(ValidationError, match=problem):
        Campus.model_validate(d)


def test_citation_validation_catches_independently_invalid_legs(campus):
    index = PassageIndex(campus)
    q = Request(origin="ENTRY", destination="LAND", depart="09:00", step_free=False)
    valid = Leg("N06", "ENTRY", "LAND", 540, 543)
    assert supported(index, q, (valid,))
    invalid = [
        replace(valid, notice="ABSENT"),
        replace(valid, origin="CAFE"),
        replace(valid, start=539, end=542),
        replace(valid, end=542),
        replace(valid, origin="LAND", target="ENTRY"),
    ]
    assert all(not supported(index, q, (leg,)) for leg in invalid)
    assert not supported(index, q.model_copy(update={"step_free": True}), (valid,))
    assert not supported(index, q, ())
