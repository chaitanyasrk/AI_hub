"""Replay a single clinic day's annotated scheduling conversation."""

from datetime import date
from importlib.resources import files
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Id = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9-]{0,23}$")]
Slot = Annotated[str, Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Event(Record):
    id: Id
    visit: Id


class Timed(Event):
    kind: Literal["book", "offer"]
    slot: Slot


class Reply(Event):
    kind: Literal["confirm", "withdraw"]
    offer: Id


class Cancel(Event):
    kind: Literal["cancel"]


Entry = Annotated[Timed | Reply | Cancel, Field(discriminator="kind")]


class Session(Record):
    day: date
    events: Annotated[tuple[Entry, ...], Field(min_length=1, max_length=150)]


class Fact(Record):
    visit: Id
    status: Literal["booked", "offered", "cancelled"]
    slot: Slot | None
    source: Id

    @model_validator(mode="after")
    def validate_slot(self):
        if (self.status == "cancelled") != (self.slot is None):
            raise ValueError("a cancelled fact has a null slot; other facts need a time")
        return self


class Draft(Record):
    facts: Annotated[tuple[Fact, ...], Field(max_length=300)]


def replay(session: Session) -> Draft:
    current: dict[str, Fact] = {}
    pending: dict[str, Fact] = {}
    seen = set()
    for e in session.events:
        if e.id in seen:
            raise ValueError(f"{e.id}: duplicate event")
        seen.add(e.id)
        fact = current.get(e.visit)
        if e.kind == "book":
            if fact is not None:
                raise ValueError(f"{e.id}: visit already exists")
            current[e.visit] = Fact(visit=e.visit, status="booked", slot=e.slot, source=e.id)
        elif fact is None or fact.status == "cancelled":
            raise ValueError(f"{e.id}: visit has no active booking")
        elif e.kind == "offer":
            pending[e.visit] = Fact(visit=e.visit, status="offered", slot=e.slot, source=e.id)
        elif e.kind == "cancel":
            current[e.visit] = Fact(visit=e.visit, status="cancelled", slot=None, source=e.id)
            pending.pop(e.visit, None)
        else:
            proposal = pending.get(e.visit)
            if proposal is None or proposal.source != e.offer:
                raise ValueError(
                    f"{e.id}: reply does not reference the current offer for this visit"
                )
            del pending[e.visit]
            if e.kind == "confirm":
                current[e.visit] = Fact(
                    visit=e.visit, status="booked", slot=proposal.slot, source=e.id
                )
    return Draft(
        facts=tuple(
            sorted([*current.values(), *pending.values()], key=lambda f: (f.visit, f.status))
        )
    )


def transcript(session: Session) -> str:
    lines = [f"Clinic date {session.day.isoformat()}. All times are clinic-local."]
    for e in session.events:
        if isinstance(e, Timed):
            line = (
                f"{e.visit} is booked for {e.slot}."
                if e.kind == "book"
                else f"Offering {e.slot} for {e.visit}."
            )
        elif isinstance(e, Reply):
            verb = "Confirmed" if e.kind == "confirm" else "Withdrew"
            line = f"{verb} offer {e.offer} for {e.visit}."
        else:
            line = f"Cancelled {e.visit}."
        lines.append(f"[{e.id}] {line}")
    return "\n".join(lines)


def resource(name: str):
    return files("visitbind").joinpath("data", name)
