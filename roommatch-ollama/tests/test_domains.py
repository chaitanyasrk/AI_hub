import json

import pytest
from pydantic import ValidationError

from roommatch.domain import Ledger, Report, Suite, read


def test_packaged_ledger_and_custom_file(tmp_path):
    ledger = read(Ledger, "tickets.json")
    path = tmp_path / "tickets.json"
    path.write_text(ledger.model_dump_json())
    assert read(Ledger, "unused", path) == ledger
    read(Suite, "cases.json").check(ledger)
    assert {t.status for t in ledger.root} == {"open", "closed"}


def test_duplicate_ids():
    ledger = read(Ledger, "tickets.json")
    with pytest.raises(ValidationError, match="Ticket IDs must be unique"):
        Ledger([ledger.root[0]] * 2)
    case = read(Suite, "cases.json").root[0]
    with pytest.raises(ValueError, match="Case IDs must be unique"):
        Suite([case] * 2).check(ledger)


@pytest.mark.parametrize(
    "change", [{"expected": "MISSING"}, {"expected": "F-110", "room": "203"}, {"site": "Elsewhere"}]
)
def test_invalid_duplicate_label(change):
    case = read(Suite, "cases.json").root[0].model_copy(update=change)
    with pytest.raises(ValueError, match="Invalid labeled duplicate"):
        Suite([case]).check(read(Ledger, "tickets.json"))


@pytest.mark.parametrize(
    "fields", [{"site": " "}, {"room": ""}, {"text": "x" * 601}, {"unknown": 123}]
)
def test_invalid_report(fields):
    with pytest.raises(ValidationError):
        Report.model_validate({"site": "Willow", "room": "101", "text": "report"} | fields)


def test_ticket_status_schema():
    raw = json.loads(read(Ledger, "tickets.json").model_dump_json())
    raw[0]["status"] = "done"
    with pytest.raises(ValidationError):
        Ledger.model_validate(raw)
