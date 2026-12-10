"""Request/response shapes for the event endpoints. Prices are decimal strings, e.g. "49.99"."""

from decimal import Decimal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field

from app.domain.event import Category, EventDetails
from app.domain.seat import Seat, SeatStatus
from app.ports.search_index import SearchCriteria
from app.services.event_service import EventDetail, EventSummary

MAX_SEATS_PER_REQUEST = 5000


class EventDetailsRequest(BaseModel):
    code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=200)
    venue: str = Field(min_length=1, max_length=200)
    category: Category
    starts_at: AwareDatetime
    ticket_price: Decimal = Field(ge=0, max_digits=10, decimal_places=2)

    def to_domain(self) -> EventDetails:
        return EventDetails(
            code=self.code,
            name=self.name,
            venue=self.venue,
            category=self.category,
            starts_at=self.starts_at,
            ticket_price=self.ticket_price,
        )


class CreateEventRequest(EventDetailsRequest):
    total_seats: int = Field(ge=1, le=MAX_SEATS_PER_REQUEST)


class AddSeatsRequest(BaseModel):
    seats: int = Field(ge=1, le=MAX_SEATS_PER_REQUEST)


class EventResponse(BaseModel):
    id: UUID
    code: str
    name: str
    venue: str
    category: Category
    starts_at: AwareDatetime
    ticket_price: Decimal
    seats_available: int

    @classmethod
    def from_summary(cls, summary: EventSummary | EventDetail) -> "EventResponse":
        event = summary.event
        return cls(
            id=event.id,
            code=event.code,
            name=event.name,
            venue=event.venue,
            category=event.category,
            starts_at=event.starts_at,
            ticket_price=event.ticket_price,
            seats_available=summary.seats_available,
        )


class SeatResponse(BaseModel):
    id: UUID
    label: str
    status: SeatStatus

    @classmethod
    def from_domain(cls, seat: Seat) -> "SeatResponse":
        return cls(id=seat.id, label=seat.label, status=seat.status)


class EventDetailResponse(EventResponse):
    seats: list[SeatResponse]

    @classmethod
    def from_detail(cls, detail: EventDetail) -> "EventDetailResponse":
        return cls(
            **EventResponse.from_summary(detail).model_dump(),
            seats=[SeatResponse.from_domain(seat) for seat in detail.seats],
        )


class SearchParams(BaseModel):
    """Query string of GET /api/events/search. Dates must include a timezone."""

    q: str | None = Field(default=None, max_length=200)
    category: Category | None = None
    date_from: AwareDatetime | None = None
    date_to: AwareDatetime | None = None
    price_min: Decimal | None = Field(default=None, ge=0)
    price_max: Decimal | None = Field(default=None, ge=0)

    def to_criteria(self) -> SearchCriteria:
        return SearchCriteria(
            query=self.q,
            category=self.category,
            date_from=self.date_from,
            date_to=self.date_to,
            price_min=self.price_min,
            price_max=self.price_max,
        )
