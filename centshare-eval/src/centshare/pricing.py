"""Exact capped proportional allocation of one synthetic header discount."""

from fractions import Fraction
from importlib.resources import files
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator

Cents = Annotated[int, Field(strict=True, ge=0, le=10**15)]
Code = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9-]{0,31}$")]


class Record(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Line(Record):
    id: Code
    net_cents: Cents
    floor_cents: Cents

    @model_validator(mode="after")
    def check_floor(self) -> Self:
        if self.floor_cents > self.net_cents:
            raise ValueError("floor exceeds net price")
        return self


class Quote(Record):
    lines: Annotated[tuple[Line, ...], Field(min_length=1, max_length=200)]

    @model_validator(mode="after")
    def check_ids(self) -> Self:
        if len({line.id for line in self.lines}) != len(self.lines):
            raise ValueError("duplicate quote line ID")
        return self


class Intent(Record):
    header_cents: Cents
    protected: tuple[Code, ...]

    @model_validator(mode="after")
    def distinct(self) -> Self:
        if len(set(self.protected)) != len(self.protected):
            raise ValueError("duplicate protected line ID")
        return self


class Share(Record):
    id: Code
    cents: Cents


class Proposal(Record):
    status: Literal["allocated", "insufficient_capacity"]
    lines: Annotated[tuple[Share, ...], Field(max_length=200)]


class Scenario(Record):
    name: str
    request: str
    quote: Quote
    confirmed: Intent

    @model_validator(mode="after")
    def check_instruction(self) -> Self:
        capacities(self.quote, self.confirmed)
        return self


def scenarios() -> dict[str, Scenario]:
    path = files("centshare").joinpath("data", "scenarios.json")
    rows = TypeAdapter(list[Scenario]).validate_json(path.read_bytes())
    return {r.name: r for r in rows}


def capacities(quote: Quote, intent: Intent) -> dict[str, int]:
    protected = set(intent.protected)
    unknown = protected - {row.id for row in quote.lines}
    if unknown:
        raise ValueError("unknown protected IDs: " + ", ".join(sorted(unknown)))
    return {r.id: 0 if r.id in protected else r.net_cents - r.floor_cents for r in quote.lines}


class Calculation(Record):
    plan: Proposal
    capacity_cents: int
    quotas: dict[str, str]
    remainder_cents_to: tuple[str, ...]


def allocate(quote: Quote, intent: Intent) -> Calculation:
    caps = capacities(quote, intent)
    capacity = sum(caps.values())
    remaining = intent.header_cents
    if remaining > capacity:
        return Calculation(
            plan=Proposal(status="insufficient_capacity", lines=()),
            capacity_cents=capacity,
            quotas={},
            remainder_cents_to=(),
        )
    active = {r.id: r.net_cents for r in quote.lines if caps[r.id]}
    quotas = {r.id: Fraction(0) for r in quote.lines}
    while remaining:
        weight = sum(active.values())
        trial = {key: Fraction(remaining * net, weight) for key, net in active.items()}
        saturated = [key for key, q in trial.items() if q >= caps[key]]
        if not saturated:
            quotas.update(trial)
            break
        for key in saturated:
            quotas[key] = Fraction(caps[key])
            remaining -= caps[key]
            del active[key]

    cents = {key: int(q) for key, q in quotas.items()}
    leftover = intent.header_cents - sum(cents.values())
    order = sorted(quotas, key=lambda k: (-(quotas[k] - cents[k]), k))
    awards = tuple(order[:leftover])
    for key in awards:
        cents[key] += 1
    plan = Proposal(
        status="allocated", lines=tuple(Share(id=k, cents=cents[k]) for k in sorted(cents))
    )
    return Calculation(
        plan=plan,
        capacity_cents=capacity,
        quotas={k: str(quotas[k]) for k in sorted(quotas)},
        remainder_cents_to=awards,
    )
