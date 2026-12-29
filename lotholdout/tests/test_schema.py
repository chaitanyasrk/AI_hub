import pytest
from pydantic import ValidationError

from lotholdout.schema import Frame, Snapshot


def test_time_order_scales_and_equivalent_offsets(raw):
    raw["cutoff"] = "2026-11-09T11:30:00+05:30"
    snapshot = Snapshot.model_validate(raw)
    earlier, later = snapshot.lots[1].frames
    assert earlier.observed_at < snapshot.cutoff < later.observed_at
    assert earlier.features() == [60.0, 4.0]


@pytest.mark.parametrize(
    "field,value",
    [
        ("observed_at", "2026-11-09T05:00:00"),
        ("temperature_c", float("nan")),
        ("temperature_c", 1001),
        ("temperature_c", -101),
        ("temperature_c", True),
        ("vibration_mm_s", -0.01),
        ("vibration_mm_s", float("inf")),
        ("vibration_mm_s", "0.5"),
        ("undeclared_signal", 0),
    ],
)
def test_invalid_telemetry(raw, field, value):
    with pytest.raises(ValidationError):
        Frame.model_validate(raw["lots"][0]["frames"][0] | {field: value})


@pytest.mark.parametrize(
    "field,value,message",
    [
        ("frames", [], "at least 1 item"),
        ("lot_id", "", "pattern"),
        ("defective", "false", "boolean"),
        ("inspected_at", "2026-11-09T02:59:00Z", "cannot precede"),
    ],
)
def test_invalid_lot(raw, field, value, message):
    raw["lots"][0][field] = value
    with pytest.raises(ValidationError, match=message):
        Snapshot.model_validate(raw)


def test_duplicate_frame_in_another_timezone(raw):
    raw["lots"][0]["frames"][0]["observed_at"] = "2026-11-09T09:30:00+05:30"
    with pytest.raises(ValidationError, match="distinct acquisition"):
        Snapshot.model_validate(raw)


def test_duplicate_lots(raw):
    raw["lots"][1]["lot_id"] = "mature"
    with pytest.raises(ValidationError, match="unique"):
        Snapshot.model_validate(raw)


@pytest.mark.parametrize("cutoff,detail", [("02", "earlier lot"), ("11", "one new lot")])
def test_unusable_cohorts(raw, cutoff, detail):
    raw["cutoff"] = f"2026-11-09T{cutoff}:00:00Z"
    with pytest.raises(ValidationError, match=detail):
        Snapshot.model_validate(raw)
