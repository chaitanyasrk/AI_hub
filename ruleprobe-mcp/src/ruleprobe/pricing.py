"""A fictional all-units tier with eight explicitly modeled configurations."""

from importlib.resources import files
from itertools import product
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Code = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9-]{0,31}$")]
Cents = Annotated[int, Field(strict=True, ge=0, le=10**14)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Quote(Record):
    id: Code
    quantity: Annotated[int, Field(strict=True, ge=1, le=10000)]
    other_quantity: Annotated[int, Field(strict=True, ge=0, le=10000)]
    unit_cents: Annotated[int, Field(strict=True, ge=1, le=10**9)]


class Menu(Record):
    break_quantity: Annotated[int, Field(strict=True, ge=1, le=20000)]
    discount_bps: Annotated[int, Field(strict=True, ge=1, le=9999)]
    quotes: Annotated[tuple[Quote, ...], Field(min_length=1, max_length=24)]

    @model_validator(mode="after")
    def unique_quotes(self) -> Self:
        if len({q.id for q in self.quotes}) != len(self.quotes):
            raise ValueError("duplicate quote ID")
        return self


class Profile(Record):
    basis: Literal["line", "cart"]
    boundary: Literal["inclusive", "strict"]
    rounding: Literal["unit", "extended"]

    @property
    def name(self) -> str:
        return f"{self.basis}-{self.boundary}-{self.rounding}"


PROFILES = tuple(
    Profile(basis=b, boundary=t, rounding=r)
    for b, t, r in product(("line", "cart"), ("inclusive", "strict"), ("unit", "extended"))
)


def load_menu() -> Menu:
    data = files("ruleprobe").joinpath("data", "menu.json")
    return Menu.model_validate_json(data.read_bytes())


def net_cents(menu: Menu, quote: Quote, profile: Profile) -> int:
    quantity = quote.quantity
    basis = quantity if profile.basis == "line" else quantity + quote.other_quantity
    minimum = menu.break_quantity + int(profile.boundary == "strict")
    if basis < minimum:
        return quantity * quote.unit_cents
    numerator = quote.unit_cents * (10000 - menu.discount_bps)
    if profile.rounding == "unit":
        return quantity * ((numerator + 5000) // 10000)
    return (quantity * numerator + 5000) // 10000
