"""Request/response shapes for bookings. Prices are decimal strings, e.g. "50.00"."""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, StrictInt

from app.domain.booking import Booking, BookingStatus


class BookRequest(BaseModel):
    # StrictInt rejects 1.5 / "2" / true at the boundary; the 1..available range is a domain rule
    # (TicketCount), so its message is the same everywhere.
    tickets: StrictInt
    seat_ids: list[UUID] | None = Field(default=None, max_length=100)


class PayRequest(BaseModel):
    """Demo payment: the user picks whether the payment goes through."""

    outcome: Literal["success", "declined"]


class BookedEventResponse(BaseModel):
    code: str
    name: str
    venue: str
    starts_at: datetime


class BookingResponse(BaseModel):
    id: UUID
    status: BookingStatus
    event_id: UUID | None
    event: BookedEventResponse
    tickets: int
    seats: list[str]
    unit_price: Decimal
    total_price: Decimal
    booked_at: datetime
    hold_expires_at: datetime

    @classmethod
    def from_domain(cls, booking: Booking) -> "BookingResponse":
        return cls(
            id=booking.id,
            status=booking.status,
            event_id=booking.event_id,
            event=BookedEventResponse(
                code=booking.event.code,
                name=booking.event.name,
                venue=booking.event.venue,
                starts_at=booking.event.starts_at,
            ),
            tickets=booking.tickets,
            seats=[seat.label for seat in booking.seats],
            unit_price=booking.unit_price,
            total_price=booking.total_price,
            booked_at=booking.booked_at,
            hold_expires_at=booking.hold_expires_at,
        )
