from datetime import date
from importlib.resources import files
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Key = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9][A-Z0-9-]{0,39}$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1200)]
Mode = Literal["linked", "flat", "flat_wide"]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Source(Record):
    id: Key
    account: Key
    available_on: date
    text: Text


class Commercial(Source):
    merchant: Key
    minor: Annotated[int, Field(strict=True, ge=0, le=10**12)]
    currency: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]

    @property
    def terms(self) -> tuple[int, str]:
        return self.minor, self.currency


class Posting(Commercial):
    invoice: Key | None
    kind: Literal["posting"]
    transaction: Key


class Invoice(Commercial):
    invoice: Key
    kind: Literal["invoice"]


class Note(Source):
    kind: Literal["note"]


Evidence = Annotated[Posting | Invoice | Note, Field(discriminator="kind")]


class Archive(Record):
    documents: tuple[Evidence, ...]

    @model_validator(mode="after")
    def unique_sources(self) -> Self:
        if len({d.id for d in self.documents}) != len(self.documents):
            raise ValueError("Source IDs must be unique")
        return self


class Inquiry(Record):
    transactions: Annotated[tuple[Key, ...], Field(min_length=1, max_length=24)]
    question: Text

    @model_validator(mode="after")
    def distinct_references(self) -> Self:
        if len(set(self.transactions)) != len(self.transactions):
            raise ValueError("Supply each transaction once")
        return self


class Case(Inquiry):
    account: Key
    as_of: date


def fixture(name: str) -> bytes:
    return files("cycle_evidence").joinpath("data", name).read_bytes()
