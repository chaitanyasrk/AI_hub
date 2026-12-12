import pytest
from pydantic import ValidationError

from tierrelay.coordinator import route
from tierrelay.pricing import REPLY, Explanation, LineChange, explain_tiers, reconcile


@pytest.mark.parametrize(
    "sku,old_qty,new_qty,old_rate,new_rate",
    [
        ("SENSOR-KIT", 1, 9, 10000, 10000),
        ("SENSOR-KIT", 9, 10, 10000, 9000),
        ("SENSOR-KIT", 24, 25, 9000, 8000),
        ("SENSOR-KIT", 25, 1, 8000, 10000),
        ("SERVICE-SEAT", 49, 50, 3500, 3000),
        ("SERVICE-SEAT", 50, 50, 3000, 3000),
        ("SENSOR-KIT", 1, 1_000_000, 10000, 8000),
    ],
)
def test_two_effects_reconcile_to_the_actual_extended_price(
    sku, old_qty, new_qty, old_rate, new_rate
):
    result = REPLY.validate_json(
        explain_tiers.invoke({"sku": sku, "before": old_qty, "after": new_qty})
    )
    assert isinstance(result, Explanation)
    assert (result.old.unit_cents, result.new.unit_cents) == (old_rate, new_rate)
    amounts = reconcile(result)
    assert amounts["quantity_effect"] == (new_qty - old_qty) * old_rate
    assert amounts["tier_effect"] == new_qty * (new_rate - old_rate)
    assert (
        amounts["quantity_effect"] + amounts["tier_effect"]
        == amounts["total_change"]
        == new_qty * new_rate - old_qty * old_rate
    )


@pytest.mark.parametrize(
    "updates",
    [
        {"before": True},
        {"before": 0},
        {"before": 1.5},
        {"after": 1000001},
        {"sku": "bad sku"},
        {"account": "private"},
    ],
)
def test_contract_rejects_invalid_or_extra_data(updates):
    with pytest.raises(ValidationError):
        LineChange.model_validate({"sku": "SKU", "before": 1, "after": 2, **updates})


@pytest.mark.parametrize(
    "question,expected",
    [
        ("compare volume tiers", "delegate"),
        ("Explain line total", "delegate"),
        ("why did the unit price change?", "delegate"),
        ("approve discount", "decline"),
        ("update the unit price", "decline"),
        ("", "decline"),
        ("weather tomorrow", "decline"),
    ],
)
def test_intent_route(question, expected):
    assert route(question) == expected
