import json

import pytest
from pydantic import ValidationError

from dockproof.cli import main
from dockproof.evaluation import examples, replay_extractor
from dockproof.models import Claim, Extraction, Receipt
from dockproof.workflow import rules_extractor, verify, workflow


def test_benchmark_labels_and_mutations(capsys):
    assert main(["bench"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["backend"] == "replay"
    assert report["rules"]["exact"] == report["rules"]["total"] == 8
    results = report["extraction"]
    assert results["exact"] == 5
    assert {row["case"] for row in results["cases"] if not row["exact"]} == {
        "split-packs",
        "two-cases",
        "backordered",
    }
    for row in results["cases"]:
        if row["result"]["status"] == "reconciled":
            assert row["exact"]
    assert report["mutations"]["schema_valid"] == report["mutations"]["sent_to_review"] == 7


def test_cli_default_and_new_file(capsys, tmp_path):
    assert main(["check"]) == 0
    rows = json.loads(capsys.readouterr().out)["items"]
    assert [(r["received_each"], r["delta_each"], r["source_lines"]) for r in rows] == [
        (24, 0, [1]),
        (9, 3, [2]),
    ]
    receipt = examples()["split-packs"].receipt
    updated = receipt.model_copy(
        update={"slip_lines": (" SHIPPED | BRG-8 | 3 CS ", "BRG-8 ; 1 EA ; SHIPPED")}
    )
    path = tmp_path / "receipt.json"
    path.write_text(updated.model_dump_json())
    assert main(["check", "--input", str(path), "--backend", "rules"]) == 0
    item = json.loads(capsys.readouterr().out)["items"][0]
    assert (item["received_each"], item["delta_each"]) == (37, 13)
    with pytest.raises(SystemExit) as exc:
        main(["check", "--input", str(path)])
    assert exc.value.code == 2
    assert "Replay covers bundled" in capsys.readouterr().err


def test_no_evidence_means_no_totals():
    receipt = examples()["two-cases"].receipt
    result = workflow(lambda _: None).invoke({"receipt": receipt})["result"]
    assert result == {
        "status": "review",
        "items": [],
        "issues": ["Model returned no usable structured extraction"],
    }
    no_manifest = receipt.model_copy(update={"slip_lines": ("NOTE: shipment pending",)})
    assert "No recognized shipment or backorder lines" in verify(no_manifest, Extraction(rows=[]))


def test_exact_source_and_unordered_sku():
    receipt = examples()["two-cases"].receipt.model_copy(
        update={"slip_lines": ("SHIPPED | EXTRA | 1 EA",)}
    )
    assert verify(receipt, rules_extractor(receipt.slip_lines)) == ["Unordered SKU on line 1"]
    assert verify(
        receipt, Extraction(rows=[Claim(line=0, sku="EXTRA", quantity=1, unit="EA")])
    ) == ["Unsupported claim on line 0", "Missing shipment on line 1"]
    assert replay_extractor()(examples()["two-cases"].receipt.slip_lines).rows[0].line == 1


@pytest.mark.parametrize(
    "change",
    [
        {"items": []},
        {"slip_lines": ["a\nb"]},
        {"order_id": "not valid"},
        {"slip_lines": []},
        {"items": [{"sku": "A", "ordered_each": 2}, {"sku": "A", "ordered_each": 1}]},
        {"items": [{"sku": "A", "ordered_each": True}]},
        {"items": [{"sku": "A", "ordered_each": 1, "each_per_case": 0}]},
    ],
)
def test_invalid_receipt(change):
    data = examples()["two-cases"].receipt.model_dump() | change
    with pytest.raises(ValidationError):
        Receipt.model_validate(data)


@pytest.mark.parametrize(
    "change", [{"unit": "BOX"}, {"quantity": True}, {"quantity": "2"}, {"extra": 1}]
)
def test_strict_extraction_types(change):
    with pytest.raises(ValidationError):
        Claim.model_validate({"line": 1, "sku": "A", "quantity": 2, "unit": "EA"} | change)
