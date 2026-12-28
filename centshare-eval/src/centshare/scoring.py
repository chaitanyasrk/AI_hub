"""DeepEval metric for a price proposal and the confirmed header instruction."""

import os
import sys
from contextlib import redirect_stdout

from pydantic import ValidationError

from .pricing import Intent, Proposal, Quote, Record, capacities

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")
os.environ.setdefault("DEEPEVAL_DISABLE_DOTENV", "1")
os.environ.setdefault("DEEPEVAL_FILE_SYSTEM", "READ_ONLY")
with redirect_stdout(sys.stderr):
    from deepeval.metrics import BaseMetric
    from deepeval.test_case import LLMTestCase


class Order(Record):
    quote: Quote
    intent: Intent


class Verdict(Record):
    balanced: bool
    within_bounds: bool
    exact: bool
    issues: tuple[str, ...]
    differences: dict[str, int]


def inspect(order: Order, expected: Proposal, raw: str) -> Verdict:
    try:
        actual = Proposal.model_validate_json(raw)
    except ValidationError:
        return Verdict(
            balanced=False,
            within_bounds=False,
            exact=False,
            issues=("invalid_proposal",),
            differences={},
        )
    if actual.status == "insufficient_capacity":
        correct = not actual.lines and expected.status == "insufficient_capacity"
        return Verdict(
            balanced=correct,
            within_bounds=correct,
            exact=correct,
            issues=() if correct else ("unsupported_refusal",),
            differences={},
        )

    caps = capacities(order.quote, order.intent)
    given = {row.id: row.cents for row in actual.lines}
    issues = []
    balanced = sum(row.cents for row in actual.lines) == order.intent.header_cents
    if not balanced:
        issues.append("header_total")
    if len(given) != len(actual.lines):
        issues.append("duplicate_line")
    if given.keys() != caps.keys():
        issues.append("line_set")
    if any(row.id in caps and row.cents > caps[row.id] for row in actual.lines):
        issues.append("line_capacity")
    if expected.status != "allocated":
        issues.append("infeasible_request")
    within_bounds = not issues
    differences = {
        row.id: given[row.id] - row.cents
        for row in expected.lines
        if row.id in given and given[row.id] != row.cents
    }
    if differences:
        issues.append("line_distribution")
    return Verdict(
        balanced=balanced,
        within_bounds=within_bounds,
        exact=not issues,
        issues=tuple(issues),
        differences=differences,
    )


class CentAllocationMetric(BaseMetric):
    threshold = 1.0

    def measure(self, test_case: LLMTestCase, *args, **kwargs) -> float:
        if test_case.expected_output is None:
            raise ValueError("expected_output must include the reference allocation")
        self.verdict = inspect(
            Order.model_validate_json(test_case.input),
            Proposal.model_validate_json(test_case.expected_output),
            test_case.actual_output or "",
        )
        self.success = self.verdict.exact
        self.score = float(self.success)
        self.reason = ", ".join(self.verdict.issues) or "Exact allocation"
        return self.score

    async def a_measure(self, test_case: LLMTestCase, *args, **kwargs) -> float:
        return self.measure(test_case)

    def is_successful(self) -> bool:
        return self.success is True

    @property
    def __name__(self) -> str:
        return "Exact CPQ line allocation"
