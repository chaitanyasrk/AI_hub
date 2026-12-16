"""Types shared by the ingestion boundary, recall tool and evaluation."""

from importlib.resources import files
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Key = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")]
Revision = Annotated[int, Field(strict=True, ge=0, le=2**63 - 1)]
Value = Annotated[int, Field(strict=True, ge=0, le=2**63 - 1)]
Term = Literal["unit_price_cents", "discount_bps", "quantity"]
Action = Literal["proposed", "confirmed", "withdrawn"]
Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Line(Record):
    tenant: Key
    quote: Key
    line: Key


class Scope(Line):
    at: Revision


class Event(Line):
    revision: Annotated[Revision, Field(gt=0)]
    thread: Key
    term: Term
    action: Action
    value: Value | None

    @model_validator(mode="after")
    def validate_value(self) -> Self:
        if (self.action == "withdrawn") != (self.value is None):
            raise ValueError("Only a withdrawal has a null value")
        if self.value is not None:
            if self.term == "discount_bps" and self.value > 10000:
                raise ValueError("Discount must be at most 10000 basis points")
            if self.term == "quantity" and self.value == 0:
                raise ValueError("Quantity must be positive")
        return self


class Answer(Record):
    status: Literal["clarify", "no_confirmation", "proposed", "confirmed", "withdrawn"]
    term: Term | None = None
    value: Value | None = None
    revision: Revision | None = None
    thread: Key | None = None


class Case(Record):
    id: Key
    scope: Scope
    question: Question
    expected: Answer


def fixture(name: str) -> bytes:
    return files("quoterecall").joinpath("data", name).read_bytes()
