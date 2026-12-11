"""Dated, site-specific handbook sections and their citable paragraphs."""

from datetime import date
from importlib.resources import files
from pathlib import Path
from typing import Annotated, Self

from langchain_core.documents import Document
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Key = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]*$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Section(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    campus: Key
    policy: Key
    effective: date
    title: Text
    paragraphs: Annotated[tuple[Text, ...], Field(min_length=1)]

    @property
    def source(self) -> str:
        return f"{self.campus}/{self.policy}@{self.effective.isoformat()}"

    def children(self) -> list[Document]:
        return [
            Document(
                page_content=paragraph,
                metadata={"source": self.source, "paragraph": number},
            )
            for number, paragraph in enumerate(self.paragraphs, start=1)
        ]


class Handbook(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sections: list[Section]

    @model_validator(mode="after")
    def unique_versions(self) -> Self:
        if len({s.source for s in self.sections}) != len(self.sections):
            raise ValueError("Duplicate campus, policy and effective date")
        return self

    def active(self, campus: str, as_of: date) -> dict[str, Section]:
        latest = {}
        for section in sorted(self.sections, key=lambda s: s.effective):
            if section.campus == campus and section.effective <= as_of:
                latest[section.policy] = section
        return {section.source: section for section in latest.values()}


def load_handbook(path: Path | None = None) -> Handbook:
    resource = path if path is not None else files("deskatlas").joinpath("data/handbook.json")
    return Handbook.model_validate_json(resource.read_bytes())
