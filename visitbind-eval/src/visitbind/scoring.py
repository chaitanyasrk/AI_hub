"""Compare multiset membership with and without the appointment and evidence bindings."""

import os
import re
import sys
from collections import Counter
from contextlib import redirect_stdout
from typing import Literal

from pydantic import ValidationError

from .ledger import Draft, Fact, Record

# The metric is deterministic and local. Configure the SDK before it imports its integrations.
os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")
os.environ.setdefault("DEEPEVAL_DISABLE_DOTENV", "1")
os.environ.setdefault("DEEPEVAL_FILE_SYSTEM", "READ_ONLY")

with redirect_stdout(sys.stderr):
    from deepeval.metrics import BaseMetric
    from deepeval.test_case import LLMTestCase


class Audit(Record):
    decision: Literal["pass", "review"]
    token_f1: float
    fact_f1: float
    evidence_f1: float
    missing: tuple[Fact, ...]
    unsupported: tuple[Fact, ...]
    error: str | None = None


def f1(reference: Counter, actual: Counter) -> float:
    total = reference.total() + actual.total()
    return 2 * (reference & actual).total() / total if total else 1.0


def tokens(draft: Draft) -> Counter:
    return Counter(
        word
        for fact in draft.facts
        for value in (fact.visit, fact.status, fact.slot or "", fact.source)
        for word in re.findall(r"[a-z0-9]+", value.lower())
    )


def facts(draft: Draft) -> Counter:
    return Counter((f.visit, f.status, f.slot) for f in draft.facts)


def compare(reference: Draft, raw: str) -> Audit:
    try:
        actual = Draft.model_validate_json(raw)
    except ValidationError as exc:
        return Audit(
            decision="review",
            token_f1=0.0,
            fact_f1=0.0,
            evidence_f1=0.0,
            missing=(),
            unsupported=(),
            error="invalid_json" if exc.errors()[0]["type"] == "json_invalid" else "invalid_schema",
        )
    expected, observed = Counter(reference.facts), Counter(actual.facts)
    return Audit(
        decision="pass" if expected == observed else "review",
        token_f1=f1(tokens(reference), tokens(actual)),
        fact_f1=f1(facts(reference), facts(actual)),
        evidence_f1=f1(expected, observed),
        missing=tuple((expected - observed).elements()),
        unsupported=tuple((observed - expected).elements()),
    )


class VisitEvidenceMetric(BaseMetric):
    threshold = 1.0

    def measure(self, test_case: LLMTestCase, *args, **kwargs) -> float:
        if test_case.expected_output is None:
            raise ValueError("expected_output must contain the reference draft")
        reference = Draft.model_validate_json(test_case.expected_output)
        self.report = compare(reference, test_case.actual_output or "")
        self.score = self.report.evidence_f1
        self.success = self.report.decision == "pass"
        self.reason = (
            self.report.error
            or f"{len(self.report.missing)} missing, {len(self.report.unsupported)} unsupported"
        )
        return self.score

    async def a_measure(self, test_case: LLMTestCase, *args, **kwargs) -> float:
        return self.measure(test_case)

    def is_successful(self) -> bool:
        return self.success is True

    @property
    def __name__(self) -> str:
        return "Appointment evidence F1"
