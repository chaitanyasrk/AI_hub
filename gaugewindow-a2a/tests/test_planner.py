from itertools import product
from pathlib import Path

import pytest
from pydantic import ValidationError

from gaugewindow.calendar import Calendar, Offer, Packet, Request, available, load_calendar
from gaugewindow.evaluation import cases
from gaugewindow.planner import reconcile, slot


@pytest.mark.parametrize("case", cases(), ids=lambda c: c["name"])
def test_exact_window_and_receipts(case):
    request = Request.model_validate(case["request"])
    line, gauge = (available(load_calendar(role), request) for role in ("line", "gauge"))
    result = reconcile(request, line, gauge)
    assert result["slot"] == case["expected"]
    assert result["status"] == ("available" if case["expected"] else "no_window")
    assert result["feasible_pairs"] >= int(case["expected"] is not None)


@pytest.mark.parametrize(
    "field,value",
    [
        ("start", 180),
        ("end", 44),
        ("duration", 0),
        ("duration", True),
        ("site", "../../north"),
        ("sku", "valve"),
        ("end", 481),
        ("extra", 1),
    ],
)
def test_invalid_request(field, value):
    with pytest.raises(ValidationError):
        Request.model_validate(cases()[0]["request"] | {field: value})


def test_duplicate_and_misfiled_calendar(monkeypatch, tmp_path):
    cal = load_calendar("line")
    with pytest.raises(ValueError, match="duplicate offer"):
        Calendar.model_validate(cal.model_dump() | {"offers": [cal.offers[0]] * 2})
    data = tmp_path / "data"
    data.mkdir()
    (data / "gauge.json").write_text(cal.model_dump_json())
    monkeypatch.setattr("gaugewindow.calendar.files", lambda _: Path(tmp_path))
    with pytest.raises(ValueError, match="calendar role mismatch"):
        load_calendar("gauge")


def test_packet_scope_revision_and_assignment():
    request = Request.model_validate(cases()[0]["request"])
    line, gauge = (available(load_calendar(role), request) for role in ("line", "gauge"))
    different = request.model_copy(update={"site": "SOUTH"})
    with pytest.raises(ValueError, match="outside requested scope"):
        Packet.model_validate(line.model_dump() | {"request": different})
    with pytest.raises(ValueError, match="revisions differ"):
        reconcile(request, line, gauge.model_copy(update={"revision": "EARLIER"}))
    for left, right in [
        (gauge, line),
        (available(load_calendar("line"), different), gauge),
        (line, available(load_calendar("gauge"), different)),
    ]:
        with pytest.raises(ValueError, match="match the assignment"):
            reconcile(request, left, right)


def test_join_matches_independent_minute_enumeration():
    # Enumerate start positions independently of the planner's interval formula.
    spans = [(start, end) for start in range(5) for end in range(start + 1, 6)]
    request = Request(site="NORTH", sku="VALVE", start=1, end=5, duration=2)
    for (ls, le), (gs, ge), bay in product(spans, spans, ("A", "B")):
        common = {"site": request.site, "sku": request.sku}
        line = Offer(id="L", bay="A", start=ls, end=le, **common)
        gauge = Offer(id="G", bay=bay, start=gs, end=ge, **common)
        times = [
            t
            for t in range(request.start, request.end - request.duration + 1)
            if line.bay == gauge.bay
            and all(
                u in range(ls, le) and u in range(gs, ge) for u in range(t, t + request.duration)
            )
        ]
        result = slot(request, line, gauge)
        assert (None if result is None else result["start"]) == next(iter(times), None)


def test_ordering_and_ties_do_not_depend_on_offer_order():
    request = Request(site="NORTH", sku="BRACKET", start=0, end=120, duration=40)
    line, gauge = (available(load_calendar(role), request) for role in ("line", "gauge"))
    original = reconcile(request, line, gauge)
    swapped = reconcile(
        request,
        line.model_copy(update={"offers": line.offers[::-1]}),
        gauge.model_copy(update={"offers": gauge.offers[::-1]}),
    )
    assert original["slot"] == swapped["slot"]
    assert original["feasible_pairs"] == swapped["feasible_pairs"] == 3
