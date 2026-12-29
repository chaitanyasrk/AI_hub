"""Schema for a retrospective export with timestamped sensor frames and final inspections."""

from typing import Annotated, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Frame(Record):
    observed_at: AwareDatetime
    temperature_c: Annotated[float, Field(strict=True, ge=-100, le=1000)]
    vibration_mm_s: Annotated[float, Field(strict=True, ge=0, le=1000)]

    def features(self) -> list[float]:
        # Fixed engineering scales: one degree C and half a millimetre/second.
        return [self.temperature_c, self.vibration_mm_s / 0.5]


class Lot(Record):
    lot_id: Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")]
    inspected_at: AwareDatetime
    defective: Annotated[bool, Field(strict=True)]
    frames: Annotated[list[Frame], Field(min_length=1)]

    @field_validator("frames")
    @classmethod
    def order_frames(cls, frames: list[Frame]) -> list[Frame]:
        if len({frame.observed_at for frame in frames}) != len(frames):
            raise ValueError("Each frame in a lot needs a distinct acquisition time")
        return sorted(frames, key=lambda frame: frame.observed_at)

    @model_validator(mode="after")
    def inspection_follows_frames(self) -> Self:
        if self.inspected_at < self.frames[-1].observed_at:
            raise ValueError("Inspection cannot precede the last sensor frame")
        return self


class Snapshot(Record):
    cutoff: AwareDatetime
    lots: Annotated[list[Lot], Field(min_length=1)]

    @model_validator(mode="after")
    def check_cohorts(self) -> Self:
        if len({lot.lot_id for lot in self.lots}) != len(self.lots):
            raise ValueError("Lot IDs must be unique")
        if not any(lot.frames[0].observed_at >= self.cutoff for lot in self.lots):
            raise ValueError("Need at least one new lot at or after the cutoff")
        if not any(
            lot.frames[0].observed_at < self.cutoff and lot.inspected_at <= self.cutoff
            for lot in self.lots
        ):
            raise ValueError("Need an earlier lot with an inspection available by the cutoff")
        return self
