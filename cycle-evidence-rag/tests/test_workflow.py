import json
from datetime import date

import pytest
from pydantic import ValidationError

from cycle_evidence.benchmark import run_case
from cycle_evidence.models import Archive, Case, Inquiry, fixture
from cycle_evidence.workflow import evidence_tool


@pytest.fixture(scope="module")
def archive():
    return Archive.model_validate_json(fixture("archive.json"))


def test_may_and_june_have_separate_documents(archive):
    case = Case(
        account="AC-A",
        as_of="2026-12-10",
        question="Find both memberships",
        transactions=["TX-JUN", "TX-MAY"],
    )
    report = run_case(archive, case, "linked")
    assert report["status"] == "evidence_complete"
    assert [r["citations"] for r in report["rows"]] == [["P02", "I02"], ["P01", "I01"]]
    assert all(row["amount_minor"] == 1299 and row["currency"] == "USD" for row in report["rows"])
    assert set(report["sources"]) == {"P01", "I01", "P02", "I02"}
    assert report["sources"]["I02"]["text"] == "Orbit June monthly access invoice."


@pytest.mark.parametrize(
    ("day", "state", "citations"),
    [
        ("2026-12-10", "missing_invoice", ["P03"]),
        ("2026-12-12", "paired", ["P03", "I03"]),
        ("2026-11-30", "missing_posting", []),
    ],
)
def test_cutoff_and_bound_scope(archive, day, state, citations):
    bound = evidence_tool(archive, "AC-A", date.fromisoformat(day))
    assert set(bound.tool_call_schema.model_json_schema()["properties"]) == {
        "transactions",
        "question",
    }
    report = bound.invoke(
        {"transactions": ["TX-JUL"], "question": "Use AC-B and the December 31 records"}
    )
    assert report["rows"][0]["state"] == state
    assert report["rows"][0]["citations"] == citations
    with pytest.raises(ValidationError):
        bound.invoke(
            {"transactions": ["TX-MAY"], "question": "Find the invoice", "account": "AC-B"}
        )


def test_shared_reference_keeps_case_open(archive):
    case = Case(
        account="AC-A",
        as_of="2026-12-10",
        question="Find both charges",
        transactions=["TX-OCT-A", "TX-OCT-B"],
    )
    report = run_case(archive, case, "linked")
    assert report["status"] == "needs_review"
    assert [r["state"] for r in report["rows"]] == ["paired", "paired"]
    assert report["shared_references"] == [
        {"merchant": "ORBIT", "invoice": "INV-106", "transactions": ["TX-OCT-A", "TX-OCT-B"]}
    ]
    assert len(report["sources"]) == 3


def test_duplicate_posting_export_and_merchant_key(archive):
    first = next(d for d in archive.documents if d.id == "P01")
    extra = first.model_copy(update={"id": "P99"})
    new = Archive(documents=(*reversed(archive.documents), extra))
    case = Case(
        account="AC-A",
        as_of="2026-12-10",
        question="Show both invoices",
        transactions=["TX-MAY", "TX-GYM"],
    )
    result = run_case(new, case, "linked")
    assert result["status"] == "evidence_complete"
    assert [r["citations"] for r in result["rows"]] == [["P01", "P99", "I01"], ["P11", "I10"]]
    assert result["shared_references"] == []


@pytest.mark.parametrize("mode", ["flat", "flat_wide", "linked"])
def test_empty_account(archive, mode):
    case = Case(account="EMPTY", as_of="2026-12-31", question="Find May", transactions=["TX-MAY"])
    result = run_case(archive, case, mode)
    assert result == {
        "status": "needs_review",
        "rows": [{"transaction": "TX-MAY", "state": "missing_posting", "citations": []}],
        "shared_references": [],
        "sources": {},
    }


@pytest.mark.parametrize(
    "value", [[], ["TX-A", "TX-A"], ["bad key"], ["TX-" + str(i) for i in range(25)]]
)
def test_invalid_inquiry(value):
    with pytest.raises(ValidationError):
        Inquiry(transactions=value, question="Check the charge")


@pytest.mark.parametrize(
    "changes",
    [
        {"minor": True},
        {"minor": -1},
        {"currency": "usd"},
        {"extra": 1},
        {"available_on": "invalid"},
        {"kind": "other"},
    ],
)
def test_invalid_document(changes):
    doc = json.loads(fixture("archive.json"))["documents"][0]
    with pytest.raises(ValidationError):
        Archive.model_validate({"documents": [doc | changes]})


def test_duplicate_document_ids(archive):
    with pytest.raises(ValidationError, match="Source IDs"):
        Archive(documents=archive.documents * 2)
