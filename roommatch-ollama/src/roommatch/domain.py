from importlib.resources import files
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, RootModel, StringConstraints, model_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=600)]
Key = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9][A-Z0-9-]{0,39}$")]


class Report(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    site: Text
    room: Text
    text: Text

    @property
    def location(self) -> tuple[str, str]:
        return self.site.casefold(), self.room.casefold()


class Ticket(Report):
    id: Key
    status: Literal["open", "closed"]


class Case(Report):
    id: Key
    expected: Key | None


class Ledger(RootModel[tuple[Ticket, ...]]):
    @model_validator(mode="after")
    def unique(self) -> Self:
        if len({item.id for item in self.root}) != len(self.root):
            raise ValueError("Ticket IDs must be unique")
        return self


class Suite(RootModel[tuple[Case, ...]]):
    root: Annotated[tuple[Case, ...], Field(min_length=1)]

    def check(self, ledger: Ledger) -> None:
        by_id = {ticket.id: ticket for ticket in ledger.root}
        if len({case.id for case in self.root}) != len(self.root):
            raise ValueError("Case IDs must be unique")
        for case in self.root:
            if case.expected is not None:
                target = by_id.get(case.expected)
                if target is None or target.status != "open" or target.location != case.location:
                    raise ValueError(f"Invalid labeled duplicate for {case.id}")


def resource_bytes(name: str) -> bytes:
    return files("roommatch").joinpath("data", name).read_bytes()


def read(model, filename: str, path: Path | None = None):
    return model.model_validate_json(
        path.read_bytes() if path is not None else resource_bytes(filename)
    )
