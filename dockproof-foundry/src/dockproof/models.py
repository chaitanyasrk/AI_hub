from importlib.resources import files
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Key = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9][A-Z0-9-]{0,31}$")]
Count = Annotated[int, Field(strict=True, ge=1, le=999999)]
SlipText = Annotated[str, StringConstraints(pattern=r"^[^\r\n]+$", min_length=1, max_length=200)]
Unit = Literal["CS", "EA"]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class OrderLine(Record):
    sku: Key
    ordered_each: Count
    each_per_case: Count | None = None


class Receipt(Record):
    order_id: Key
    slip_order_id: Key
    items: Annotated[tuple[OrderLine, ...], Field(min_length=1, max_length=100)]
    slip_lines: Annotated[tuple[SlipText, ...], Field(min_length=1, max_length=100)]

    @model_validator(mode="after")
    def unique_items(self) -> Self:
        if len({item.sku for item in self.items}) != len(self.items):
            raise ValueError("Purchase order SKUs must be unique")
        return self


class Claim(Record):
    model_config = ConfigDict(strict=True)
    line: int
    sku: str
    quantity: int
    unit: Unit


class Extraction(Record):
    rows: list[Claim]


def fixture(filename: str) -> bytes:
    return files("dockproof").joinpath("data", filename).read_bytes()
