"""One fixed quote, its pricing switches, and observed or bounded net prices."""

from fractions import Fraction
from importlib.resources import files
from pathlib import Path
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Key = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,39}$")]
Cents = Annotated[int, Field(strict=True, ge=0, le=10**12)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Scenario(Record):
    active: Annotated[tuple[Key, ...], Field(max_length=6)]


class Receipt(Scenario):
    receipt: Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")]
    net_cents: Cents


class Missing(Scenario):
    lower_cents: Cents
    upper_cents: Cents

    @model_validator(mode="after")
    def valid_limits(self) -> Self:
        if self.lower_cents > self.upper_cents:
            raise ValueError("Scenario lower bound exceeds its upper bound")
        return self


class Book(Record):
    factors: Annotated[tuple[Key, ...], Field(min_length=1, max_length=6)]
    scenarios: Annotated[tuple[Receipt | Missing, ...], Field(min_length=2, max_length=64)]

    def mask(self, active: tuple[str, ...]) -> int:
        if len(set(active)) != len(active) or set(active) - set(self.factors):
            raise ValueError("Switches must be unique and belong to this book")
        return sum(1 << self.factors.index(name) for name in active)

    def table(self) -> dict[int, Receipt | Missing]:
        return {self.mask(s.active): s for s in self.scenarios}

    @model_validator(mode="after")
    def valid_coverage(self) -> Self:
        if len(set(self.factors)) != len(self.factors):
            raise ValueError("Factor names must be unique")
        table = self.table()
        size = 2 ** len(self.factors)
        if len(table) != size or len(self.scenarios) != size:
            raise ValueError("Include exactly one entry for every switch combination")
        receipts = [s.receipt for s in self.scenarios if isinstance(s, Receipt)]
        if len(set(receipts)) != len(receipts):
            raise ValueError("Receipt identifiers must be unique")
        if not all(isinstance(table[i], Receipt) for i in (0, size - 1)):
            raise ValueError("The original and final quotes both require receipts")
        return self


class Effect(Record):
    factor: str
    lower_cents: Fraction
    midpoint_cents: Fraction
    ridge_estimate_cents: Fraction
    direction: str
    upper_cents: Fraction
    standalone_cents: int | None


class Replay(Record):
    active: tuple[str, ...]
    total_width_reduction_cents: Fraction


def read_fixture(name: str) -> bytes:
    return files("cartcoalition").joinpath("data", name).read_bytes()


def load_book(path: Path | None = None, *, complete: bool = False) -> Book:
    if path is not None:
        return Book.model_validate_json(path.read_bytes())
    return Book.model_validate_json(read_fixture("complete.json" if complete else "partial.json"))
