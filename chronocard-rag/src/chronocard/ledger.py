"""Dated full editions of synthetic line bulletins."""

import re
from datetime import UTC, datetime
from importlib.resources import files
from typing import Annotated, Literal, Self

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator


def instant(value: object) -> datetime:
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("use a timestamp with Z or an explicit UTC offset")
    return value.astimezone(UTC)


Time = Annotated[datetime, BeforeValidator(instant)]
Id = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9-]{0,31}$")]
Phrase = Annotated[str, Field(min_length=1, max_length=240)]
Mode = Literal["both_clocks", "event_only", "publication_only"]
Status = Literal["cited", "no_publication", "no_period", "unknown_topic", "ambiguous_topic"]


def tokens(text: str) -> tuple[str, ...]:
    return tuple(re.findall(r"[a-z0-9]+", text.casefold()))


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


class Topic(Record):
    id: Id
    aliases: Annotated[tuple[Phrase, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def usable_aliases(self) -> Self:
        if any(not tokens(alias) for alias in self.aliases):
            raise ValueError("empty topic alias after normalization")
        return self


class Passage(Record):
    id: Id
    start: Time
    end: Time | None = None
    text: Phrase

    @model_validator(mode="after")
    def valid_interval(self) -> Self:
        if self.end is not None and self.end <= self.start:
            raise ValueError("interval end must follow start")
        return self

    def covers(self, event: datetime) -> bool:
        return self.start <= event and (self.end is None or event < self.end)


class Edition(Record):
    id: Id
    line: Id
    topic: Id
    published: Time
    passages: tuple[Passage, ...]

    @model_validator(mode="after")
    def disjoint_intervals(self) -> Self:
        ids = [p.id for p in self.passages]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate passage ID within edition")
        for earlier, later in zip(self.passages, self.passages[1:]):
            if earlier.end is None or earlier.end > later.start:
                raise ValueError("passages must be ordered and disjoint")
        return self


class Ledger(Record):
    topics: tuple[Topic, ...]
    editions: tuple[Edition, ...]

    @model_validator(mode="after")
    def stable_identity(self) -> Self:
        topics = {t.id for t in self.topics}
        if len(topics) != len(self.topics):
            raise ValueError("duplicate topic")
        ids, publications = set(), set()
        for e in self.editions:
            if e.topic not in topics:
                raise ValueError("unknown edition topic")
            key = (e.line, e.topic, e.published)
            if e.id in ids or key in publications:
                raise ValueError("duplicate edition ID or publication instant")
            ids.add(e.id)
            publications.add(key)
        return self


class Question(Record):
    question: Phrase
    line: Id
    event: Time
    as_of: Time


class Evidence(Record):
    status: Status
    topics: tuple[str, ...]
    edition: str | None = None
    published: Time | None = None
    passage: Passage | None = None


class Answer(Evidence):
    request: Question
    text: str


def fixture(name: str) -> bytes:
    return files("chronocard").joinpath("data", name).read_bytes()


def load_ledger() -> Ledger:
    return Ledger.model_validate_json(fixture("ledger.json"))
