"""Paired first-frame evaluation with explicit provenance for each training policy."""

from collections.abc import Iterator
from typing import Literal

from langchain.tools import tool
from sklearn.neighbors import KNeighborsClassifier

from .schema import Frame, Lot, Snapshot

Policy = Literal["as_of_cutoff", "late_labels", "sibling_frames"]


def training_rows(
    snapshot: Snapshot, policy: Policy, ordered_lots: list[Lot]
) -> Iterator[tuple[Lot, Frame]]:
    for lot in ordered_lots:
        if lot.frames[0].observed_at >= snapshot.cutoff:
            if policy == "sibling_frames":
                for frame in lot.frames[1:]:
                    yield lot, frame
        elif policy != "as_of_cutoff" or lot.inspected_at <= snapshot.cutoff:
            for frame in lot.frames:
                if frame.observed_at < snapshot.cutoff:
                    yield lot, frame


@tool
def evaluate_policy(snapshot: Snapshot, policy: Policy) -> dict:
    """Fit a nearest-neighbor classifier and audit its training evidence at the cutoff."""
    lots = sorted(snapshot.lots, key=lambda lot: lot.lot_id)
    held_out = [lot for lot in lots if lot.frames[0].observed_at >= snapshot.cutoff]
    test_ids = {lot.lot_id for lot in held_out}
    rows = list(training_rows(snapshot, policy, lots))
    model = KNeighborsClassifier(n_neighbors=1, algorithm="kd_tree")
    model.fit([frame.features() for _, frame in rows], [lot.defective for lot, _ in rows])
    features = [lot.frames[0].features() for lot in held_out]
    predicted = model.predict(features)
    neighbors = model.kneighbors(features, return_distance=False)

    counts = {"true_positive": 0, "false_positive": 0, "true_negative": 0, "false_negative": 0}
    predictions = []
    for lot, prediction, (index,) in zip(held_out, predicted, neighbors, strict=True):
        prefix = "true" if prediction == lot.defective else "false"
        suffix = "positive" if prediction else "negative"
        counts[f"{prefix}_{suffix}"] += 1
        nearest_lot, nearest_frame = rows[index]
        predictions.append(
            {
                "lot_id": lot.lot_id,
                "defective": lot.defective,
                "predicted_defective": bool(prediction),
                "neighbor_lot": nearest_lot.lot_id,
                "neighbor_time": nearest_frame.observed_at.isoformat(),
            }
        )
    train_ids = {lot.lot_id for lot, _ in rows}
    correct = counts["true_positive"] + counts["true_negative"]
    return {
        "evaluated_lots": len(held_out),
        "correct": correct,
        "accuracy": correct / len(held_out),
        "confusion": counts,
        "training_frames": len(rows),
        "training_lots": len(train_ids),
        "test_lots_in_training": sorted(train_ids & test_ids),
        "late_label_lots": sorted(
            {lot.lot_id for lot, _ in rows if lot.inspected_at > snapshot.cutoff}
        ),
        "frames_at_or_after_cutoff": sum(frame.observed_at >= snapshot.cutoff for _, frame in rows),
        "predictions": predictions,
    }
