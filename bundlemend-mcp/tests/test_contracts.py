import pytest
from pydantic import ValidationError

from bundlemend.catalog import Catalog, Quote, load_catalog

BASE = load_catalog().model_dump(mode="json")


@pytest.mark.parametrize(
    "replacement",
    [
        {"products": []},
        {"products": BASE["products"] * 2},
        {"products": [{"sku": "X", "cents": True}]},
        {"products": [{"sku": "X", "cents": -1}]},
        {"rules": BASE["rules"] * 2},
        {"rules": [dict(BASE["rules"][0], maximum=3)]},
        {"rules": [dict(BASE["rules"][0], minimum=2, maximum=1)]},
        {"rules": [dict(BASE["rules"][1], choices=["UNKNOWN"])]},
        {"rules": [dict(BASE["rules"][1], choices=["EXPORT"])]},
        {"rules": [dict(BASE["rules"][1], choices=[])]},
        {"rules": [dict(BASE["rules"][0], skus=["CORE", "CORE"])]},
    ],
)
def test_catalog_rejects_malformed_rules_or_prices(replacement):
    with pytest.raises(ValidationError):
        Catalog.model_validate(BASE | replacement)


@pytest.mark.parametrize(
    "data",
    [
        {"selected": ["EXPORT", "EXPORT"]},
        {"selected": ["bad sku"]},
        {"selected": [], "frozen": ["PLUS", "PLUS"]},
        {"selected": [], "quantity": 2},
        {"selected": [], "objective": "unknown"},
    ],
)
def test_rejects_invalid_quotes(data):
    with pytest.raises(ValidationError):
        Quote.model_validate(data)
