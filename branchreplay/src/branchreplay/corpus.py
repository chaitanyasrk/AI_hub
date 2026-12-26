"""Frozen fixture schema. Shard and slice membership survive row withdrawal."""

from importlib.resources import files
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Queue = Literal["CARDS", "STATEMENTS", "TRANSFERS"]
QUEUES: tuple[Queue, ...] = ("CARDS", "STATEMENTS", "TRANSFERS")
SHARDS = 3
SLICES = 4
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class Example(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    text: Text
    queue: Queue


class Ticket(Example):
    id: Annotated[str, Field(pattern=r"^[A-Z0-9][A-Z0-9-]{0,39}$")]
    shard: Annotated[int, Field(strict=True, ge=0, lt=SHARDS)]
    slice: Annotated[int, Field(strict=True, ge=0, lt=SLICES)]


class Corpus(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    seed: Annotated[tuple[Example, ...], Field(min_length=1)]
    tuning: tuple[Ticket, ...]
    probes: Annotated[tuple[Example, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def verify(self) -> Self:
        if {row.queue for row in self.seed} != set(QUEUES):
            raise ValueError("the seed must represent all three queues")
        if len({row.id for row in self.tuning}) != len(self.tuning):
            raise ValueError("duplicate tuning ID")
        known = {row.text.casefold() for row in (*self.seed, *self.tuning)}
        probes = {row.text.casefold() for row in self.probes}
        if probes & known or len(probes) != len(self.probes):
            raise ValueError("probe texts must be distinct and held out")
        return self


def load(path: Path | None = None) -> Corpus:
    source = path if path is not None else files("branchreplay").joinpath("data", "shift.json")
    return Corpus.model_validate_json(source.read_bytes())
