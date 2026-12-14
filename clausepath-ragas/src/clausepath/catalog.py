"""Policy cards, conditional cross-references, and a separate evaluation suite."""

from importlib.resources import files
from pathlib import Path
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Key = Annotated[str, StringConstraints(pattern=r"^[A-Z][A-Z0-9-]{0,31}$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class CrossReference(Record):
    target: Key
    cues: Annotated[tuple[Text, ...], Field(min_length=1)]


class Card(Record):
    id: Key
    title: Text
    body: Text
    links: tuple[CrossReference, ...] = ()


class Catalog(Record):
    cards: Annotated[tuple[Card, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def check_links(self) -> Self:
        ids = {card.id for card in self.cards}
        if len(ids) != len(self.cards):
            raise ValueError("Duplicate policy ID")
        for card in self.cards:
            targets = [link.target for link in card.links]
            if card.id in targets or len(set(targets)) != len(targets) or set(targets) - ids:
                raise ValueError(f"Invalid cross-reference on {card.id}")
        return self


class Case(Record):
    id: Key
    question: Text
    reference: tuple[Key, ...]


class Suite(Record):
    cases: Annotated[tuple[Case, ...], Field(min_length=1)]

    def check(self, book: Catalog) -> None:
        ids = {card.id for card in book.cards}
        if len({case.id for case in self.cases}) != len(self.cases):
            raise ValueError("Duplicate case ID")
        if not any(case.reference for case in self.cases):
            raise ValueError("At least one answerable case is required")
        for case in self.cases:
            if set(case.reference) - ids or len(set(case.reference)) != len(case.reference):
                raise ValueError(f"Invalid reference IDs for {case.id}")


def load(model, name: str, path: Path | None):
    resource = path if path is not None else files("clausepath").joinpath("data", name)
    return model.model_validate_json(resource.read_bytes())
