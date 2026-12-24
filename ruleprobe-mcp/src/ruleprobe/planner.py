"""Filter the version space, then select an experiment that separates profile pairs."""

from collections import defaultdict
from functools import cache
from typing import Annotated, Literal

from pydantic import Field

from .pricing import PROFILES, Cents, Code, Menu, Profile, Quote, Record, net_cents

Policy = Literal["lookahead", "greedy", "fixed"]


class Receipt(Record):
    probe: Code
    net_cents: Cents


class Request(Record):
    observations: Annotated[tuple[Receipt, ...], Field(max_length=48)] = ()
    allowed: Annotated[tuple[Code, ...], Field(max_length=24)] | None = None
    remaining: Annotated[int, Field(strict=True, ge=0, le=24)] = 8
    policy: Policy = "lookahead"


class Outcome(Record):
    net_cents: int
    profiles: tuple[str, ...]


class Experiment(Record):
    quote: Quote
    separated_pairs: int
    outcomes: tuple[Outcome, ...]


class Plan(Record):
    status: Literal[
        "test_next", "identified", "indistinguishable", "budget_exhausted", "inconsistent"
    ]
    candidates: tuple[str, ...]
    agreed_settings: dict[str, str]
    next_quote: Experiment | None = None
    conflict: tuple[Receipt, ...] = ()


class Planner:
    def __init__(self, menu: Menu):
        self.menu = menu
        self.profiles = {p.name: p for p in PROFILES}
        self.totals = {q.id: {p.name: net_cents(menu, q, p) for p in PROFILES} for q in menu.quotes}

    def validate(self, request: Request) -> None:
        named = {r.probe for r in request.observations} | set(request.allowed or ())
        unknown = named.difference(self.totals)
        if unknown:
            raise ValueError("unknown quote ID: " + ", ".join(sorted(unknown)))

    def survivors(self, observations: tuple[Receipt, ...]) -> tuple[str, ...]:
        return tuple(
            p
            for p in self.profiles
            if all(self.totals[r.probe][p] == r.net_cents for r in observations)
        )

    def conflict(self, observations: tuple[Receipt, ...]) -> tuple[Receipt, ...]:
        # Dropping an observation only enlarges the candidate set. One pass suffices.
        unique = tuple(dict.fromkeys(observations))
        core = unique
        for r in unique:
            trial = tuple(x for x in core if x != r)
            if not self.survivors(trial):
                core = trial
        return core

    def options(
        self, candidates: tuple[str, ...], allowed: tuple[str, ...] | None
    ) -> list[Experiment]:
        options = []
        for q in self.menu.quotes:
            if allowed is not None and q.id not in allowed:
                continue
            groups = defaultdict(list)
            for p in candidates:
                groups[self.totals[q.id][p]].append(p)
            if len(groups) <= 1:
                continue
            separated = (len(candidates) ** 2 - sum(len(g) ** 2 for g in groups.values())) // 2
            options.append(
                Experiment(
                    quote=q,
                    separated_pairs=separated,
                    outcomes=tuple(
                        Outcome(net_cents=c, profiles=tuple(g)) for c, g in sorted(groups.items())
                    ),
                )
            )
        return options

    def choose(self, options: list[Experiment], request: Request) -> Experiment:
        if request.policy == "fixed":
            return options[0]
        if request.policy == "greedy":
            return max(options, key=lambda o: o.separated_pairs)

        # Each surviving profile is equally likely. A leaf of size k contributes
        # k*k remaining candidates across its k worlds. Each test costs one per world.
        @cache
        def best_cost(names: tuple[str, ...], depth: int) -> tuple[int, int]:
            terminal = (len(names) ** 2, 0)
            if depth == 0 or len(names) == 1:
                return terminal
            return min(
                (cost(option, depth) for option in self.options(names, request.allowed)),
                default=terminal,
            )

        def cost(option: Experiment, depth: int) -> tuple[int, int]:
            ambiguity = quotes = 0
            for group in option.outcomes:
                residual, future_quotes = best_cost(group.profiles, depth - 1)
                ambiguity += residual
                quotes += len(group.profiles) + future_quotes
            return ambiguity, quotes

        return min(options, key=lambda o: cost(o, request.remaining))

    def plan(self, request: Request, candidates: tuple[str, ...]) -> Plan:
        agreed = {}
        for key in Profile.model_fields:
            values = {getattr(self.profiles[p], key) for p in candidates}
            if len(values) == 1:
                agreed[key] = values.pop()
        common = {"candidates": candidates, "agreed_settings": agreed}
        if not candidates:
            return Plan(
                status="inconsistent", conflict=self.conflict(request.observations), **common
            )
        if len(candidates) == 1:
            return Plan(status="identified", **common)
        options = self.options(candidates, request.allowed)
        if not options:
            return Plan(status="indistinguishable", **common)
        if request.remaining == 0:
            return Plan(status="budget_exhausted", **common)
        chosen = self.choose(options, request)
        return Plan(status="test_next", next_quote=chosen, **common)
