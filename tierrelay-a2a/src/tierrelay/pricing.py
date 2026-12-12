"""All-units volume pricing for two fictional USD price schedules."""

from typing import Annotated, Literal

from langchain_core.tools import tool
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

Quantity = Annotated[int, Field(strict=True, ge=1, le=1_000_000)]
Sku = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9-]{0,31}$")]


class LineChange(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    sku: Sku
    before: Quantity
    after: Quantity


class NoSchedule(LineChange):
    status: Literal["unknown_sku"] = "unknown_sku"


class Snapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    minimum: int = Field(ge=1)
    unit_cents: int = Field(gt=0)


class Explanation(LineChange):
    status: Literal["explained"] = "explained"
    currency: Literal["USD"] = "USD"
    old: Snapshot
    new: Snapshot


REPLY = TypeAdapter(Annotated[Explanation | NoSchedule, Field(discriminator="status")])
# Descending inclusive minimum quantity, followed by the all-units price in cents.
SCHEDULES = {
    "SENSOR-KIT": ((25, 8000), (10, 9000), (1, 10000)),
    "SERVICE-SEAT": ((50, 3000), (1, 3500)),
}


@tool
def explain_tiers(sku: Sku, before: Quantity, after: Quantity) -> str:
    """Find both all-units tiers for a SKU and return a typed pricing observation."""
    change = LineChange(sku=sku, before=before, after=after)
    if sku not in SCHEDULES:
        return NoSchedule(**change.model_dump()).model_dump_json()

    def snapshot(quantity: int) -> Snapshot:
        minimum, price = next(tier for tier in SCHEDULES[sku] if quantity >= tier[0])
        return Snapshot(minimum=minimum, unit_cents=price)

    return Explanation(
        **change.model_dump(), old=snapshot(before), new=snapshot(after)
    ).model_dump_json()


def reconcile(reply: Explanation) -> dict[str, int]:
    """Hold the original rate fixed first, then reprice the new quantity."""
    old_total = reply.before * reply.old.unit_cents
    new_total = reply.after * reply.new.unit_cents
    return {
        "old_total": old_total,
        "new_total": new_total,
        "quantity_effect": (reply.after - reply.before) * reply.old.unit_cents,
        "tier_effect": reply.after * (reply.new.unit_cents - reply.old.unit_cents),
        "total_change": new_total - old_total,
    }
