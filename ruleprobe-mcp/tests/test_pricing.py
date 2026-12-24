from decimal import ROUND_HALF_UP, Decimal
from itertools import product

import pytest
from pydantic import ValidationError

from ruleprobe.evaluation import load_receipts
from ruleprobe.planner import Request
from ruleprobe.pricing import PROFILES, Menu, Quote, load_menu, net_cents


@pytest.mark.parametrize("profile", PROFILES, ids=lambda p: p.name)
def test_frozen_receipts_and_currency_reference(profile):
    menu = load_menu()
    recorded = load_receipts()[profile.name]
    assert recorded == {q.id: net_cents(menu, q, profile) for q in menu.quotes}
    for qty, other, cents in product((1, 5, 9, 10, 11, 17), (0, 1, 4, 12), (1, 5, 999, 1001, 1004)):
        q = Quote(id="GRID", quantity=qty, other_quantity=other, unit_cents=cents)
        count = qty if profile.basis == "line" else qty + other
        unit = Decimal(cents) / 100
        if (count == 10 and profile.boundary == "inclusive") or count > 10:
            unit *= Decimal(".875")
        cent = Decimal(".01")
        amount = (
            unit.quantize(cent, rounding=ROUND_HALF_UP) * qty
            if profile.rounding == "unit"
            else (unit * qty).quantize(cent, rounding=ROUND_HALF_UP)
        )
        assert net_cents(menu, q, profile) == int(amount * 100)


@pytest.mark.parametrize(
    "patch",
    [
        {"quantity": 0},
        {"quantity": True},
        {"other_quantity": -1},
        {"unit_cents": 1.1},
        {"id": "bad"},
        {"account": "no"},
    ],
)
def test_invalid_quote(patch):
    base = load_menu().quotes[0].model_dump()
    with pytest.raises(ValidationError):
        Quote.model_validate(base | patch)


def test_duplicate_menu_ids():
    data = load_menu().model_dump()
    with pytest.raises(ValidationError, match="duplicate quote"):
        Menu.model_validate(data | {"quotes": (data["quotes"][0],) * 2})


@pytest.mark.parametrize(
    "payload",
    [
        {"remaining": -1},
        {"remaining": False},
        {"policy": "random"},
        {"observations": [{"probe": "BLENDED", "net_cents": -1}]},
    ],
)
def test_request_contract(payload):
    with pytest.raises(ValidationError):
        Request.model_validate(payload)
