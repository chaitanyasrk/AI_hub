from importlib.resources import files
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Code = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9][A-Z0-9-]{0,23}$")]
Cue = tuple[Code, Code, Code]
Revision = Annotated[int, Field(strict=True, ge=0, le=2**31 - 1)]
Policy = Literal["append", "edit"]


class Record(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Event(Record):
    site: Code
    revision: Annotated[Revision, Field(gt=0)]
    cue: Cue
    shelf: Code | None


class Ledger(Record):
    tokens: Annotated[tuple[Code, ...], Field(min_length=1, max_length=1024)]
    shelves: Annotated[tuple[Code, ...], Field(min_length=2, max_length=128)]
    events: Annotated[tuple[Event, ...], Field(max_length=10000)]

    @model_validator(mode="after")
    def check_codes_and_revisions(self) -> Self:
        tokens, shelves = set(self.tokens), set(self.shelves)
        if len(tokens) != len(self.tokens) or len(shelves) != len(self.shelves):
            raise ValueError("Token and shelf vocabularies each require unique entries")
        seen = {}
        for event in self.events:
            if not tokens.issuperset(event.cue) or (
                event.shelf is not None and event.shelf not in shelves
            ):
                raise ValueError("Event contains an undeclared token or shelf")
            key = event.site, event.revision
            if seen.setdefault(key, event) != event:
                raise ValueError(f"Conflicting event for {event.site} revision {event.revision}")
        return self


class Settings(Record):
    site: Code = "CEDAR"
    at: Revision = 16
    width: Annotated[int, Field(strict=True, ge=4, le=128)] = 32
    seed: Annotated[int, Field(strict=True, ge=0, le=2**32 - 1)] = 23
    policy: Policy = "edit"


class Scan(Record):
    cue: Cue


def fixture(name: str) -> bytes:
    return files("shelfsignal").joinpath("data", name).read_bytes()
