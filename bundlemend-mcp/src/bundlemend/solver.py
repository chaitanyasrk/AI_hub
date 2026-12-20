"""Binary configuration optimization with a shared deadline for conflict extraction."""

from time import monotonic

from ortools.sat.python import cp_model

from .catalog import Catalog, Conflict, Quote, RequiresAny, Rule


class Unproven(Exception):
    """The solver could not certify the requested result within its budget."""


def solve(
    catalog: Catalog,
    quote: Quote,
    rules: tuple[Rule, ...],
    frozen: tuple[str, ...],
    *,
    optimize: bool,
    deadline: float,
) -> set[str] | None:
    model = cp_model.CpModel()
    lines = {sku: model.new_bool_var(sku) for sku in catalog.prices}
    for rule in rules:
        if isinstance(rule, RequiresAny):
            model.add(sum(lines[s] for s in rule.choices) >= lines[rule.sku])
        else:
            model.add_linear_constraint(
                sum(lines[s] for s in rule.skus), rule.minimum, rule.maximum
            )
    for sku in frozen:
        model.add(lines[sku] == int(sku in quote.selected))
    if optimize:
        edits = sum(1 - bit if sku in quote.selected else bit for sku, bit in lines.items())
        prices = catalog.prices
        cost = sum(prices[sku] * bit for sku, bit in lines.items())
        if quote.objective == "fewest_edits":
            model.minimize(edits * (sum(prices.values()) + 1) + cost)
        else:
            model.minimize(cost * (len(lines) + 1) + edits)
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise Unproven
    solver.parameters.max_time_in_seconds = remaining
    status = solver.solve(model)
    if status == cp_model.INFEASIBLE:
        return None
    if status == cp_model.MODEL_INVALID:
        raise RuntimeError("invalid internal CP-SAT model")
    if status == cp_model.OPTIMAL or (not optimize and status == cp_model.FEASIBLE):
        return {sku for sku, bit in lines.items() if solver.value(bit)}
    raise Unproven


def irreducible_conflict(catalog: Catalog, quote: Quote, deadline: float) -> Conflict:
    """Delete each constraint whose removal leaves the candidate set infeasible."""
    rules = catalog.rules
    frozen = quote.frozen
    for rule in catalog.rules:
        trial = tuple(item for item in rules if item.id != rule.id)
        if solve(catalog, quote, trial, frozen, optimize=False, deadline=deadline) is None:
            rules = trial
    for sku in quote.frozen:
        trial = tuple(item for item in frozen if item != sku)
        if solve(catalog, quote, rules, trial, optimize=False, deadline=deadline) is None:
            frozen = trial
    return Conflict(
        rules=tuple(r.id for r in rules),
        must_select=tuple(sorted(set(frozen).intersection(quote.selected))),
        must_omit=tuple(sorted(set(frozen).difference(quote.selected))),
    )
