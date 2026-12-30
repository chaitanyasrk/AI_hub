"""Read a single worksheet with explicit vertical and horizontal parent-header spans."""

from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from typing import Annotated, Literal

from langchain_core.documents import Document
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Axis = Literal["district", "branch", "record", "channel"]
AXES: tuple[Axis, ...] = ("district", "branch", "record", "channel")
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Span = tuple[Annotated[int, Field(strict=True, ge=3)], Annotated[int, Field(strict=True, ge=3)]]


class Book(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sheet: Annotated[str, Field(pattern=r"^[A-Za-z][A-Za-z0-9_]{0,47}$")]
    cells: Annotated[list[list[Text | None]], Field(min_length=3)]
    row_spans: list[Span]
    column_spans: list[Span]
    aliases: dict[Axis, dict[Text, list[Text]]] = Field(default_factory=dict)


def column_name(position: int) -> str:
    if position < 1:
        raise ValueError("Column positions start at one")
    letters = ""
    while position:
        position, digit = divmod(position - 1, 26)
        letters = chr(65 + digit) + letters
    return letters


def parent_headers(values: list[str | None], spans: list[Span]) -> list[tuple[str, int]]:
    anchors = list(range(3, 3 + len(values)))
    for start, end in sorted(spans):
        if not 3 <= start < end < 3 + len(values):
            raise ValueError("A header span must cover consecutive in-range cells")
        if values[start - 3] is None or any(
            values[i - 3] is not None or anchors[i - 3] != i for i in range(start + 1, end + 1)
        ):
            raise ValueError("A merged header needs one anchor and empty, unclaimed cells")
        for i in range(start + 1, end + 1):
            anchors[i - 3] = start
    resolved = []
    for anchor in anchors:
        value = values[anchor - 3]
        if value is None:
            raise ValueError("Blank parent header outside a declared span")
        resolved.append((value, anchor))
    return resolved


def headings(
    parents: list[tuple[str, int]], leaves: list[str | None]
) -> list[tuple[str, str, int]]:
    result = []
    seen = set()
    for (parent, anchor), leaf in zip(parents, leaves, strict=True):
        if leaf is None or (parent, leaf) in seen:
            raise ValueError("Each axis needs a leaf and a unique parent/leaf pair")
        result.append((parent, leaf, anchor))
        seen.add((parent, leaf))
    return result


@dataclass
class Sheet:
    title: str
    documents: list[Document]
    vocabulary: dict[Axis, dict[str, list[str]]]

    @classmethod
    def parse(cls, book: Book) -> "Sheet":
        top, leaves, *body = book.cells
        if len(top) < 3 or any(len(row) != len(top) for row in book.cells):
            raise ValueError("Worksheet must be rectangular with two header rows and columns")
        rows = headings(
            parent_headers([row[0] for row in body], book.row_spans), [row[1] for row in body]
        )
        cols = headings(parent_headers(top[2:], book.column_spans), leaves[2:])
        docs = []
        vocab: dict[Axis, dict[str, list[str]]] = {axis: {} for axis in AXES}
        for r, (district, branch, parent_row) in enumerate(rows, start=3):
            for c, (record, channel, parent_col) in enumerate(cols, start=3):
                address = f"{column_name(c)}{r}"
                labels = dict(zip(AXES, (district, branch, record, channel), strict=True))
                for axis in AXES:
                    vocab[axis][labels[axis]] = book.aliases.get(axis, {}).get(labels[axis], [])
                value = book.cells[r - 1][c - 1]
                docs.append(
                    Document(
                        page_content=value or "",
                        metadata={
                            **labels,
                            "cell": address,
                            "headers": [
                                f"A{parent_row}",
                                f"B{r}",
                                f"{column_name(parent_col)}1",
                                f"{column_name(c)}2",
                            ],
                        },
                    )
                )
        for axis, configured in book.aliases.items():
            if configured.keys() - vocab[axis].keys():
                raise ValueError(f"Alias references an absent {axis} header")
        return cls(book.sheet, docs, vocab)


def load_sheet(path: Path | None = None) -> Sheet:
    source = path or files("cellledger").joinpath("data", "routing.json")
    return Sheet.parse(Book.model_validate_json(source.read_bytes()))
