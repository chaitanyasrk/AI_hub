"""Extract alleged shipments, check the original evidence, then convert to individual units."""

import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .models import Claim, Extraction, Receipt
from .provider import Extractor

SKU = r"[A-Z0-9][A-Z0-9-]{0,31}"
QTY = r"[1-9][0-9]{0,5}"
NORMAL = re.compile(
    rf"(?P<kind>SHIPPED|BACKORDER)\s*\|\s*(?P<sku>{SKU})\s*\|\s*(?P<quantity>{QTY})\s+(?P<unit>EA|CS)"
)
REVERSED = re.compile(
    rf"(?P<sku>{SKU})\s*;\s*(?P<quantity>{QTY})\s+(?P<unit>EA|CS)\s*;\s*(?P<kind>SHIPPED|BACKORDER)"
)


def parse_slip(lines: tuple[str, ...]) -> tuple[dict[int, Claim], list[str]]:
    issues = []
    expected = {}
    manifest_rows = 0
    for i, text in enumerate(lines, start=1):
        text = text.strip()
        if text.startswith("NOTE:"):
            continue
        match = NORMAL.fullmatch(text) or REVERSED.fullmatch(text)
        if match is None:
            issues.append(f"Unsupported slip text on line {i}")
            continue
        manifest_rows += 1
        if match["kind"] == "SHIPPED":
            expected[i] = Claim(
                line=i, sku=match["sku"], quantity=int(match["quantity"]), unit=match["unit"]
            )
    if not manifest_rows:
        issues.append("No recognized shipment or backorder lines")
    return expected, issues


def rules_extractor(lines: tuple[str, ...]) -> Extraction:
    expected, _ = parse_slip(lines)
    return Extraction(rows=list(expected.values()))


def verify(receipt: Receipt, extraction: Extraction | None) -> list[str]:
    expected, issues = parse_slip(receipt.slip_lines)
    if receipt.order_id != receipt.slip_order_id:
        issues.append("Purchase order reference mismatch")
    if extraction is None:
        return [*issues, "Model returned no usable structured extraction"]
    seen = set()
    catalog = {item.sku: item for item in receipt.items}
    for claim in extraction.rows:
        if claim.line in seen:
            issues.append(f"Repeated citation on line {claim.line}")
        seen.add(claim.line)
        if expected.get(claim.line) != claim:
            issues.append(f"Unsupported claim on line {claim.line}")
        elif (item := catalog.get(claim.sku)) is None:
            issues.append(f"Unordered SKU on line {claim.line}")
        elif claim.unit == "CS" and item.each_per_case is None:
            issues.append(f"Missing case size for {claim.sku}")
    for missing in sorted(expected.keys() - seen):
        issues.append(f"Missing shipment on line {missing}")
    return issues


def reconcile(receipt: Receipt, extraction: Extraction) -> list[dict]:
    quantities = {item.sku: 0 for item in receipt.items}
    sources = {item.sku: [] for item in receipt.items}
    sizes = {item.sku: item.each_per_case for item in receipt.items}
    for claim in extraction.rows:
        multiplier = sizes[claim.sku] if claim.unit == "CS" else 1
        quantities[claim.sku] += claim.quantity * multiplier
        sources[claim.sku].append(claim.line)
    return [
        {
            "sku": item.sku,
            "ordered_each": item.ordered_each,
            "received_each": quantities[item.sku],
            "delta_each": quantities[item.sku] - item.ordered_each,
            "source_lines": sorted(sources[item.sku]),
        }
        for item in receipt.items
    ]


class Input(TypedDict):
    receipt: Receipt


class State(Input, total=False):
    extraction: Extraction | None
    issues: list[str]
    result: dict


def workflow(extractor: Extractor):
    def extract(state: State):
        return {"extraction": extractor(state["receipt"].slip_lines)}

    def check(state: State):
        return {"issues": verify(state["receipt"], state["extraction"])}

    def complete(state: State):
        rows = reconcile(state["receipt"], state["extraction"])
        return {"result": {"status": "reconciled", "items": rows, "issues": []}}

    def review(state: State):
        return {"result": {"status": "review", "items": [], "issues": state["issues"]}}

    graph = StateGraph(State, input_schema=Input)
    for name, node in (
        ("extract", extract),
        ("check", check),
        ("complete", complete),
        ("review", review),
    ):
        graph.add_node(name, node)
    graph.add_edge(START, "extract")
    graph.add_edge("extract", "check")
    graph.add_conditional_edges(
        "check", lambda s: "review" if s["issues"] else "complete", ["review", "complete"]
    )
    graph.add_edge("review", END)
    graph.add_edge("complete", END)
    return graph.compile()
