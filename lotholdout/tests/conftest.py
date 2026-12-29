from importlib.resources import files

import pytest

from lotholdout.schema import Snapshot


@pytest.fixture
def demo():
    return Snapshot.model_validate_json(
        files("lotholdout").joinpath("data", "demo.json").read_bytes()
    )


@pytest.fixture
def raw():
    def frame(hour, temperature):
        return {
            "observed_at": f"2026-11-09T{hour:02}:00:00Z",
            "temperature_c": temperature,
            "vibration_mm_s": 2,
        }

    def lot(name, hours, temperature, inspected, defective):
        return {
            "lot_id": name,
            "frames": [frame(hour, temperature) for hour in hours],
            "inspected_at": f"2026-11-09T{inspected:02}:00:00Z",
            "defective": defective,
        }

    return {
        "cutoff": "2026-11-09T06:00:00Z",
        "lots": [
            lot("mature", [3, 4], 40, 6, False),
            lot("straddling", [7, 5], 60, 8, True),
            lot("new", [6, 7], 65, 9, True),
            lot("solo", [10], 40, 10, False),
        ],
    }
