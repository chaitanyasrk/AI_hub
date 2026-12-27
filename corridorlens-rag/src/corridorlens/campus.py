"""A small, validated document collection for a single local day."""

from importlib.resources import files
from pathlib import Path
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Code = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9-]{0,31}$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
Minute = Annotated[int, Field(strict=True, ge=0, le=1440)]
Clock = Annotated[str, Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")]


class Record(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Request(Record):
    origin: Text
    destination: Text
    depart: Clock
    step_free: Annotated[bool, Field(strict=True)] = False

    @property
    def minute(self) -> int:
        hour, minute = map(int, self.depart.split(":"))
        return 60 * hour + minute


def clock(minute: int) -> str:
    return f"{minute // 60:02}:{minute % 60:02}"


class Window(Record):
    start: Minute
    end: Minute

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if self.start >= self.end:
            raise ValueError("opening must precede closing")
        return self


class Place(Record):
    id: Code
    name: Text
    aliases: tuple[Text, ...]


class Notice(Record):
    id: Code
    origin: Code
    target: Code
    minutes: Annotated[int, Field(strict=True, ge=1, le=1440)]
    step_free: Annotated[bool, Field(strict=True)]
    two_way: Annotated[bool, Field(strict=True)]
    windows: tuple[Window, ...]
    title: Text
    quote: Text

    @model_validator(mode="after")
    def disjoint(self) -> Self:
        if self.origin == self.target:
            raise ValueError("passage endpoints must differ")
        if any(a.end >= b.start for a, b in zip(self.windows, self.windows[1:])):
            raise ValueError("list disjoint windows in order; merge adjacent windows")
        return self


class Campus(Record):
    name: Text
    places: Annotated[tuple[Place, ...], Field(min_length=1, max_length=256)]
    notices: Annotated[tuple[Notice, ...], Field(max_length=2048)]

    @model_validator(mode="after")
    def consistent(self) -> Self:
        places = {p.id for p in self.places}
        if len(places) != len(self.places) or len({n.id for n in self.notices}) != len(
            self.notices
        ):
            raise ValueError("duplicate place or notice ID")
        if any(n.origin not in places or n.target not in places for n in self.notices):
            raise ValueError("notice references an unknown place")
        return self


def load(path: Path | None = None) -> Campus:
    source = path if path is not None else files("corridorlens").joinpath("data", "campus.json")
    return Campus.model_validate_json(source.read_bytes())
