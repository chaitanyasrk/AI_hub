from time import monotonic
from unittest.mock import patch

import pytest
from ortools.sat.python import cp_model

from bundlemend import solver
from bundlemend.catalog import Catalog, Quote, load_catalog
from bundlemend.workflow import build_tool


@pytest.fixture(scope="module")
def tool():
    return build_tool(load_catalog())


def test_policies_choose_different_repairs(tool):
    quote = {"selected": ["EXPORT"], "frozen": ["EXPORT"]}
    edits = tool.invoke(quote)
    price = tool.invoke(quote | {"objective": "lowest_price"})
    assert edits.initial_violations == ("ONE-EDITION", "EXPORT-PATH")
    assert edits.before_cents == 2000
    assert edits.proposal.added == ("PLUS",)
    assert edits.proposal.total_cents == 14000
    assert price.proposal.added == ("AUDIT", "CORE", "GATE")
    assert price.proposal.total_cents == 7500


def test_valid_quote_can_be_repriced(tool):
    initial = {"selected": ["EXPORT", "PLUS"], "frozen": ["EXPORT"]}
    assert tool.invoke(initial).status == "unchanged"
    price = tool.invoke(initial | {"objective": "lowest_price"})
    assert price.initial_violations == ()
    assert price.proposal.removed == ("PLUS",)
    assert price.proposal.total_cents == 7500


def test_conflict_isolates_three_pins_and_one_rule(tool):
    result = tool.invoke({"selected": ["EXPORT"], "frozen": ["EXPORT", "PLUS", "GATE", "LOCAL"]})
    assert result.status == "blocked"
    assert result.proposal is None
    assert result.conflict.rules == ("EXPORT-PATH",)
    assert result.conflict.must_select == ("EXPORT",)
    assert result.conflict.must_omit == ("GATE", "PLUS")


def test_catalog_can_be_inconsistent_without_frozen_lines():
    group = {"kind": "cardinality", "skus": ["FREE"]}
    catalog = Catalog.model_validate(
        {
            "products": [{"sku": "FREE", "cents": 0}],
            "rules": [
                group | {"id": "YES", "minimum": 1, "maximum": 1},
                group | {"id": "NO", "minimum": 0, "maximum": 0},
            ],
        }
    )
    result = build_tool(catalog).invoke({"selected": []})
    assert result.conflict.rules == ("YES", "NO")
    assert result.conflict.must_select == result.conflict.must_omit == ()


@pytest.mark.parametrize("frozen,selected", [([], ["OTHER"]), (["OTHER"], [])])
def test_unknown_sku(tool, frozen, selected):
    with pytest.raises(ValueError, match="unknown SKU: OTHER"):
        tool.invoke({"selected": selected, "frozen": frozen})


@pytest.mark.parametrize("answer", [{"EXPORT"}, {"CORE"}])
def test_output_gate_rejects_rule_or_lock_breach(tool, answer):
    with (
        patch.object(solver, "solve", return_value=answer),
        pytest.raises(RuntimeError, match="independent feasibility"),
    ):
        tool.invoke({"selected": ["EXPORT"], "frozen": ["EXPORT"]})


@pytest.mark.parametrize("method", ["solve", "irreducible_conflict"])
def test_incomplete_search_withholds_proposal_and_conflict(tool, method):
    with patch.object(solver, method, side_effect=solver.Unproven):
        result = tool.invoke({"selected": ["EXPORT"], "frozen": ["EXPORT", "PLUS", "GATE"]})
    assert result.status == "review"
    assert result.proposal is result.conflict is None


def low_level(optimize, deadline):
    catalog = load_catalog()
    return solver.solve(catalog, Quote(selected=()), (), (), optimize=optimize, deadline=deadline)


def test_exhausted_budget():
    with pytest.raises(solver.Unproven):
        low_level(True, 0)


@pytest.mark.parametrize(
    "status,optimize,error",
    [
        (cp_model.FEASIBLE, True, solver.Unproven),
        (cp_model.UNKNOWN, False, solver.Unproven),
        (cp_model.MODEL_INVALID, False, RuntimeError),
    ],
)
def test_solver_statuses(status, optimize, error):
    with patch.object(cp_model.CpSolver, "solve", return_value=status), pytest.raises(error):
        low_level(optimize, monotonic() + 4)


def test_feasibility_witness_suffices_when_extracting_conflict():
    with (
        patch.object(cp_model.CpSolver, "solve", return_value=cp_model.FEASIBLE),
        patch.object(cp_model.CpSolver, "value", return_value=0),
    ):
        assert low_level(False, monotonic() + 4) == set()
