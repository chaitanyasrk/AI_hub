import hashlib
import json

from .models import Archive, Case, Mode, fixture
from .workflow import evidence_tool


def run_case(archive: Archive, case: Case, mode: Mode) -> dict:
    tool = evidence_tool(archive, case.account, case.as_of, mode)
    return tool.invoke({"question": case.question, "transactions": case.transactions})


def evaluate(archive: Archive, cases: list[dict], mode: Mode) -> dict:
    results = []
    hits = returned = required = false_complete = 0
    for item in cases:
        case = Case.model_validate(item["case"])
        expected = item["expected"]
        memo = run_case(archive, case, mode)
        expected_status = (
            "evidence_complete"
            if not expected["shared"] and all(s == "paired" for s in expected["states"])
            else "needs_review"
        )
        false_complete += int(
            memo["status"] == "evidence_complete" and expected_status == "needs_review"
        )
        states = []
        citations = []
        terms = []
        for row, labels in zip(memo["rows"], expected["citations"], strict=True):
            ids = row["citations"]
            hits += len(set(ids) & set(labels))
            returned += len(ids)
            required += len(labels)
            states.append(row["state"])
            citations.append(ids)
            terms.append(
                [row["amount_minor"], row["currency"]] if row["state"] == "paired" else None
            )
        shared = [
            [r["merchant"], r["invoice"], *r["transactions"]] for r in memo["shared_references"]
        ]
        actual = {"states": states, "citations": citations, "paired_terms": terms, "shared": shared}
        exact = memo["status"] == expected_status and actual == expected
        results.append(
            {
                "case": item["name"],
                "exact": exact,
                "status": memo["status"],
                "expected_status": expected_status,
                "actual": actual,
                "expected": expected,
            }
        )
    return {
        "exact_cases": sum(r["exact"] for r in results),
        "total_cases": len(results),
        "false_complete": false_complete,
        "citation_hits": hits,
        "returned_citations": returned,
        "required_citations": required,
        "cases": results,
    }


def benchmark() -> dict:
    raw = fixture("archive.json")
    labels = fixture("cases.json")
    archive = Archive.model_validate_json(raw)
    cases = json.loads(labels)
    return {
        "archive_sha256": hashlib.sha256(raw).hexdigest(),
        "labels_sha256": hashlib.sha256(labels).hexdigest(),
        "modes": {m: evaluate(archive, cases, m) for m in ("flat", "flat_wide", "linked")},
    }
