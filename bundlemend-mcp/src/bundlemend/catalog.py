"""Contracts for the bundled synthetic catalog and read-only repair proposals."""

from importlib.resources import files
from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

Identifier = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9_-]{0,31}$")]
Objective = Literal["fewest_edits", "lowest_price"]


def unique(values: tuple) -> tuple:
    if len(set(values)) != len(values):
        raise ValueError("duplicate identifiers")
    return values


SkuList = Annotated[tuple[Identifier, ...], Field(max_length=24), AfterValidator(unique)]


class Contract(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Product(Contract):
    sku: Identifier
    cents: Annotated[int, Field(strict=True, ge=0, le=100_000_000)]


class RequiresAny(Contract):
    kind: Literal["requires_any"]
    id: Identifier
    sku: Identifier
    choices: Annotated[SkuList, Field(min_length=1)]

    @model_validator(mode="after")
    def distinct_target(self) -> Self:
        if self.sku in self.choices:
            raise ValueError("a prerequisite must differ from its trigger")
        return self


class Cardinality(Contract):
    kind: Literal["cardinality"]
    id: Identifier
    skus: Annotated[SkuList, Field(min_length=1)]
    minimum: Annotated[int, Field(strict=True, ge=0)]
    maximum: Annotated[int, Field(strict=True, ge=0)]

    @model_validator(mode="after")
    def valid_range(self) -> Self:
        if not self.minimum <= self.maximum <= len(self.skus):
            raise ValueError("invalid cardinality range")
        return self


Rule = Annotated[RequiresAny | Cardinality, Field(discriminator="kind")]


class Catalog(Contract):
    products: Annotated[tuple[Product, ...], Field(min_length=1, max_length=24)]
    rules: Annotated[tuple[Rule, ...], Field(max_length=64)]

    @property
    def prices(self) -> dict[str, int]:
        return {product.sku: product.cents for product in self.products}

    @model_validator(mode="after")
    def check_references(self) -> Self:
        unique(tuple(p.sku for p in self.products))
        unique(tuple(r.id for r in self.rules))
        for rule in self.rules:
            refs = (rule.sku, *rule.choices) if isinstance(rule, RequiresAny) else rule.skus
            if set(refs).difference(self.prices):
                raise ValueError(f"{rule.id} references an unknown SKU")
        return self


class Quote(Contract):
    selected: SkuList
    frozen: SkuList = ()
    objective: Objective = "fewest_edits"


class Conflict(Contract):
    rules: tuple[str, ...]
    must_select: tuple[str, ...]
    must_omit: tuple[str, ...]


class Proposal(Contract):
    selected: tuple[str, ...]
    added: tuple[str, ...]
    removed: tuple[str, ...]
    total_cents: int


class Plan(Contract):
    status: Literal["unchanged", "repair", "blocked", "review"]
    objective: Objective
    initial_violations: tuple[str, ...]
    before_cents: int
    proposal: Proposal | None = None
    conflict: Conflict | None = None


def load_catalog() -> Catalog:
    resource = files("bundlemend").joinpath("data/catalog.json")
    return Catalog.model_validate_json(resource.read_bytes())


def violations(rules: tuple[Rule, ...], selected: set[str]) -> tuple[str, ...]:
    broken = []
    for rule in rules:
        if isinstance(rule, RequiresAny):
            valid = rule.sku not in selected or not selected.isdisjoint(rule.choices)
        else:
            valid = rule.minimum <= len(selected.intersection(rule.skus)) <= rule.maximum
        if not valid:
            broken.append(rule.id)
    return tuple(broken)
