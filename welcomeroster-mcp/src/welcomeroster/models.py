"""Validated records for one block of simultaneous visitor-service requests."""

from importlib.resources import files
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Identifier = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,39}$")]
Language = Annotated[str, Field(pattern=r"^[a-z]{2,3}(-[a-z0-9]{2,8})*$", max_length=32)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Offer(Record):
    language: Language
    channel: Literal["desk", "phone", "video"]


class Request(Offer):
    id: Identifier
    topic: Note


class Guide(Record):
    id: Identifier
    offers: Annotated[tuple[Offer, ...], Field(min_length=1, max_length=64)]
    experience: Note


class Shift(Record):
    requests: Annotated[tuple[Request, ...], Field(min_length=1, max_length=64)]
    guides: Annotated[tuple[Guide, ...], Field(max_length=64)]

    @model_validator(mode="after")
    def unique_ids(self) -> Self:
        for records in (self.requests, self.guides):
            if len({record.id for record in records}) != len(records):
                raise ValueError("IDs must be distinct within requests and within guides")
        return self


class Match(Record):
    request: str
    guide: str
    fit_milli: int


class Plan(Record):
    matches: list[Match]
    waiting: list[str]
    covered: int
    total_fit_milli: int


class Shortage(Record):
    requests: list[str]
    eligible_guides: list[str]
    short_by: int


class Comparison(Record):
    first_come: Plan
    whole_shift: Plan
    shortage: Shortage | None


def load_shift(path: Path | None = None) -> Shift:
    source = path or files("welcomeroster").joinpath("data", "welcome.json")
    return Shift.model_validate_json(source.read_bytes())
