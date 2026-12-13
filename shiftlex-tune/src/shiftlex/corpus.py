"""A split-aware work-order fixture with checks against exact example reuse."""

import re
from importlib.resources import files
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, RootModel, StringConstraints, model_validator

Queue = Literal["label", "seal", "count"]
Split = Literal["source_train", "target_tune", "source_eval", "target_eval"]
QUEUES = ("count", "label", "seal")
SPLITS = ("source_train", "target_tune", "source_eval", "target_eval")
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Order(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    id: Text
    split: Split
    queue: Queue
    note: Text


class Corpus(RootModel[list[Order]]):
    root: Annotated[list[Order], Field(min_length=1)]

    @model_validator(mode="after")
    def validate_partitions(self) -> Self:
        if len({row.id for row in self.root}) != len(self.root):
            raise ValueError("Work-order IDs must be unique")
        keys = [tuple(re.findall(r"\b\w\w+\b", row.note.lower())) for row in self.root]
        if not all(keys):
            raise ValueError("Each note must contain a token of at least two characters")
        if len(set(keys)) != len(keys):
            raise ValueError("Repeated normalized note in the corpus")
        for split in SPLITS:
            if {row.queue for row in self.rows(split)} != set(QUEUES):
                raise ValueError(f"Missing queue in {split}")
        return self

    def rows(self, split: str) -> list[Order]:
        return sorted((row for row in self.root if row.split == split), key=lambda row: row.id)


def load_corpus(path: Path | None = None) -> Corpus:
    source = path if path is not None else files("shiftlex").joinpath("data/orders.json")
    return Corpus.model_validate_json(source.read_bytes())
