"""Contracts shared by the two independently served shift calendars."""

from importlib.resources import files
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

RoleName = Literal["line", "gauge"]
Code = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9-]{0,39}$")]
Minute = Annotated[int, Field(strict=True, ge=0, le=480)]


class Record(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Span(Record):
    start: Minute
    end: Minute

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if self.end <= self.start:
            raise ValueError("end must be after start")
        return self


class Request(Span):
    site: Code
    sku: Code
    duration: Annotated[int, Field(strict=True, ge=1, le=480)]

    @model_validator(mode="after")
    def fits_horizon(self) -> Self:
        if self.duration > self.end - self.start:
            raise ValueError("duration exceeds request horizon")
        return self


class Offer(Span):
    id: Code
    site: Code
    bay: Code
    sku: Code

    def supports(self, request: Request) -> bool:
        return (
            self.site == request.site
            and self.sku == request.sku
            and min(self.end, request.end) - max(self.start, request.start) >= request.duration
        )


class Calendar(Record):
    revision: Code
    role: RoleName
    offers: Annotated[tuple[Offer, ...], Field(max_length=256)]

    @model_validator(mode="after")
    def unique_ids(self) -> Self:
        if len({offer.id for offer in self.offers}) != len(self.offers):
            raise ValueError("duplicate offer ID")
        return self


class Packet(Calendar):
    request: Request

    @model_validator(mode="after")
    def scoped(self) -> Self:
        if any(not offer.supports(self.request) for offer in self.offers):
            raise ValueError("offer outside requested scope")
        return self


def load_calendar(role: RoleName) -> Calendar:
    path = files("gaugewindow").joinpath("data", f"{role}.json")
    calendar = Calendar.model_validate_json(path.read_bytes())
    if calendar.role != role:
        raise ValueError("calendar role mismatch")
    return calendar


def available(calendar: Calendar, request: Request) -> Packet:
    return Packet(
        revision=calendar.revision,
        role=calendar.role,
        request=request,
        offers=tuple(o for o in calendar.offers if o.supports(request)),
    )
