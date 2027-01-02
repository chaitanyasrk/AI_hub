"""Declared lot scope, physical acquisition IDs and document lineage."""

from graphlib import CycleError, TopologicalSorter
from importlib.resources import files
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Key = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,47}$")]
Value = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{0,39}$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=600)]
Mode = Literal["flat", "trace", "register"]
MODES: tuple[Mode, ...] = ("flat", "trace", "register")


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Entry(Record):
    id: Key
    lot: Key
    attribute: Value
    value: Value
    text: Text


class Observation(Entry):
    kind: Literal["observation"]
    capture: Key


class Copy(Entry):
    kind: Literal["copy"]
    parents: Annotated[tuple[Key, ...], Field(min_length=1, max_length=32)]


DocumentEntry = Annotated[Observation | Copy, Field(discriminator="kind")]


class Register(Record):
    entries: Annotated[tuple[DocumentEntry, ...], Field(min_length=1, max_length=512)]

    @model_validator(mode="after")
    def validate_links(self) -> Self:
        docs = {d.id: d for d in self.entries}
        if len(docs) != len(self.entries):
            raise ValueError("Document IDs must be unique")
        graph = TopologicalSorter()
        for doc in self.entries:
            if isinstance(doc, Copy):
                if len(set(doc.parents)) != len(doc.parents):
                    raise ValueError("Repeated parent ID within one copy")
                for parent in doc.parents:
                    linked = docs.get(parent)
                    if linked and (linked.lot, linked.attribute) != (doc.lot, doc.attribute):
                        raise ValueError("A parent must address the same lot and attribute")
                graph.add(doc.id, *doc.parents)
        try:
            graph.prepare()
        except CycleError as exc:
            raise ValueError("Document lineage contains a cycle") from exc
        return self


class Query(Record):
    lot: Key
    attribute: Value
    question: Text
    k: Annotated[int, Field(strict=True, ge=1, le=32)] = 3


def read_fixture(name: str) -> bytes:
    return files("packwitness").joinpath("data", name).read_bytes()


def load_register(path: Path | None = None) -> Register:
    return Register.model_validate_json(
        path.read_bytes() if path else read_fixture("register.json")
    )
