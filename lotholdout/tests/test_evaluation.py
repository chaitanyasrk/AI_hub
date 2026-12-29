from copy import deepcopy

import pytest
from pydantic import ValidationError

from lotholdout.benchmark import evaluate_policy
from lotholdout.schema import Snapshot
from lotholdout.workflow import POLICIES, build_graph


def run(snapshot):
    return build_graph().invoke({"snapshot": snapshot})["report"]


def test_matched_outcomes_and_provenance(demo):
    report = run(demo)
    policies = report["policies"]
    assert report["evaluated_lots"] == 16
    assert report["accuracy_change_pp"] == {"admit_late_labels": 25.0, "add_sibling_frames": 25.0}
    ids = [f"new-{i:02}" for i in range(1, 17)]
    pending = [f"pending-{i:02}" for i in range(1, 17)]
    for policy, correct, frames, train_lots, errors, late_ids, overlap in [
        ("as_of_cutoff", 8, 48, 16, 4, [], []),
        ("late_labels", 12, 96, 32, 2, pending, []),
        ("sibling_frames", 16, 128, 48, 0, ids + pending, ids),
    ]:
        summary = policies[policy]
        assert summary["training_frames"] == frames
        assert summary["training_lots"] == train_lots
        assert summary["correct"] == correct
        assert summary["accuracy"] == correct / 16
        assert summary["late_label_lots"] == late_ids
        assert summary["test_lots_in_training"] == overlap
        assert summary["frames_at_or_after_cutoff"] == 2 * len(overlap)
        assert summary["confusion"] == {
            "true_positive": 8 - errors,
            "true_negative": 8 - errors,
            "false_positive": errors,
            "false_negative": errors,
        }
        assert [p["lot_id"] for p in summary["predictions"]] == ids
        for prediction in summary["predictions"]:
            neighbor = next(lot for lot in demo.lots if lot.lot_id == prediction["neighbor_lot"])
            assert any(
                f.observed_at.isoformat() == prediction["neighbor_time"] for f in neighbor.frames
            )
            assert prediction["predicted_defective"] == neighbor.defective


def test_cutoff_boundaries_single_frame_and_straddling_lots(raw):
    policies = run(Snapshot.model_validate(raw))["policies"]
    safe = policies["as_of_cutoff"]
    assert (safe["training_frames"], safe["training_lots"], safe["correct"]) == (2, 1, 1)
    late = policies["late_labels"]
    assert (late["training_frames"], late["frames_at_or_after_cutoff"]) == (3, 0)
    assert late["late_label_lots"] == ["straddling"]
    siblings = policies["sibling_frames"]
    assert siblings["test_lots_in_training"] == ["new"]
    assert siblings["training_frames"] == 4
    assert siblings["frames_at_or_after_cutoff"] == 1
    assert siblings["late_label_lots"] == ["new", "straddling"]


def test_no_contamination_possible_when_no_training_data_is_added(raw):
    raw["lots"] = [raw["lots"][0], raw["lots"][-1]]
    report = run(Snapshot.model_validate(raw))
    assert len({str(report["policies"][key]) for key in POLICIES}) == 1
    assert list(report["accuracy_change_pp"].values()) == [0, 0]


def test_order_invariance_even_on_equal_distances(raw):
    raw["lots"].append(deepcopy(raw["lots"][0]) | {"lot_id": "tie", "defective": True})
    ordered = run(Snapshot.model_validate(raw))
    raw["lots"].reverse()
    for lot in raw["lots"]:
        lot["frames"].reverse()
    assert run(Snapshot.model_validate(raw)) == ordered


def test_future_truth_cannot_change_admissible_predictions(demo):
    before = evaluate_policy.invoke({"snapshot": demo, "policy": "as_of_cutoff"})
    raw = demo.model_dump()
    for lot in raw["lots"]:
        if lot["inspected_at"] > demo.cutoff:
            lot["defective"] = not lot["defective"]
    after = evaluate_policy.invoke(
        {"snapshot": Snapshot.model_validate(raw), "policy": "as_of_cutoff"}
    )
    for first, second in zip(before["predictions"], after["predictions"], strict=True):
        assert first["predicted_defective"] == second["predicted_defective"]
        assert first["neighbor_lot"] == second["neighbor_lot"]
        assert first["defective"] != second["defective"]


def test_tool_rejects_unknown_policy(demo):
    with pytest.raises(ValidationError):
        evaluate_policy.invoke({"snapshot": demo, "policy": "row_random"})
