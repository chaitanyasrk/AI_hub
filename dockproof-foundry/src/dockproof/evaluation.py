from typing import Annotated

from pydantic import Field, TypeAdapter

from .models import Extraction, Receipt, Record, fixture
from .provider import Extractor, live_extractor
from .workflow import rules_extractor, workflow


class Case(Record):
    name: str
    receipt: Receipt
    expected_received_each: dict[str, int] | None


class Mutation(Record):
    name: str
    case: str
    extraction: Extraction


class Sample(Record):
    lines: tuple[str, ...]
    extraction: Extraction | None


class Capture(Record):
    model: str
    digest: str
    ollama: str
    langchain_openai: str
    samples: Annotated[list[Sample], Field(min_length=1)]


def examples() -> dict[str, Case]:
    cases = TypeAdapter(list[Case]).validate_json(fixture("cases.json"))
    return {case.name: case for case in cases}


def replay_extractor():
    capture = Capture.model_validate_json(fixture("capture.json"))
    samples = {sample.lines: sample.extraction for sample in capture.samples}

    def extract(lines: tuple[str, ...]) -> Extraction | None:
        if lines not in samples:
            raise ValueError(
                "Replay covers bundled slip text only. Select foundry or ollama for new text."
            )
        return samples[lines]

    return extract


def extractor_for(backend: str) -> Extractor:
    if backend == "rules":
        return rules_extractor
    if backend == "replay":
        return replay_extractor()
    return live_extractor(backend)


def score(cases: dict[str, Case], extractor: Extractor) -> dict:
    graph = workflow(extractor)
    outcomes = []
    for case in cases.values():
        result = graph.invoke({"receipt": case.receipt})["result"]
        received = None
        if result["status"] == "reconciled":
            received = {row["sku"]: row["received_each"] for row in result["items"]}
        outcomes.append(
            {
                "case": case.name,
                "exact": received == case.expected_received_each,
                "expected_received_each": case.expected_received_each,
                "result": result,
            }
        )
    return {
        "exact": sum(row["exact"] for row in outcomes),
        "total": len(outcomes),
        "cases": outcomes,
    }


def benchmark(backend: str = "replay") -> dict:
    cases = examples()
    mutations = TypeAdapter(list[Mutation]).validate_json(fixture("mutations.json"))
    checks = []
    for mutation in mutations:
        altered = workflow(lambda _, candidate=mutation.extraction: candidate)
        result = altered.invoke({"receipt": cases[mutation.case].receipt})["result"]
        checks.append(
            {"name": mutation.name, "status": result["status"], "issues": result["issues"]}
        )
    return {
        "backend": backend,
        "extraction": score(cases, extractor_for(backend)),
        "rules": score(cases, rules_extractor),
        "mutations": {
            "schema_valid": len(checks),
            "sent_to_review": sum(r["status"] == "review" for r in checks),
            "cases": checks,
        },
    }
