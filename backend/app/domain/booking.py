"""Booking aggregate: a hold on specific seats that becomes confirmed, failed, expired or cancelled."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from uuid import UUID, uuid4

from app.domain.errors import EventStartedError, HoldExpiredError, InvalidBookingStateError, ValidationError
from app.domain.event import Event
from app.domain.seat import Seat


class BookingStatus(StrEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    FAILED = "failed"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class TicketCount:
    """Kata rule: a whole number of tickets, at least 1, no more than the seats available."""

    def __init__(self, value: object, seats_available: int) -> None:
        # bool is an int subclass in Python; True must not count as 1 ticket.
        if not isinstance(value, int) or isinstance(value, bool):
            raise ValidationError("Number of tickets must be a whole number")
        if value < 1:
            raise ValidationError("Number of tickets must be at least 1")
        if value > seats_available:
            raise ValidationError(
                f"{value} tickets requested but only {seats_available} seats are available"
            )
        self._value = value

    @property
    def value(self) -> int:
        return self._value


@dataclass(frozen=True)
class EventSnapshot:
    """Event details as they were when booked, so the booking survives event edits and deletion."""

    code: str
    name: str
    venue: str
    starts_at: datetime

    @classmethod
    def of(cls, event: Event) -> "EventSnapshot":
        return cls(code=event.code, name=event.name, venue=event.venue, starts_at=event.starts_at)


@dataclass(frozen=True)
class BookedSeat:
    seat_id: UUID | None  # None once the seat itself has been deleted with its event
    label: str


class Booking:
    def __init__(
        self,
        id: UUID,
        user_id: UUID,
        event_id: UUID | None,
        event: EventSnapshot,
        seats: Sequence[BookedSeat],
        unit_price: Decimal,
        status: BookingStatus,
        booked_at: datetime,
        hold_expires_at: datetime,
    ) -> None:
        self._id = id
        self._user_id = user_id
        self._event_id = event_id
        self._event = event
        self._seats = tuple(seats)
        self._unit_price = unit_price
        self._status = status
        self._booked_at = booked_at
        self._hold_expires_at = hold_expires_at

    @classmethod
    def create_pending(
        cls, user_id: UUID, event: Event, seats: Sequence[Seat], now: datetime, hold: timedelta
    ) -> "Booking":
        return cls(
            id=uuid4(),
            user_id=user_id,
            event_id=event.id,
            event=EventSnapshot.of(event),
            seats=[BookedSeat(seat.id, seat.label) for seat in seats],
            unit_price=event.ticket_price,  # price at booking time, per the kata
            status=BookingStatus.PENDING,
            booked_at=now,
            hold_expires_at=now + hold,
        )

    @property
    def id(self) -> UUID:
        return self._id

    @property
    def user_id(self) -> UUID:
        return self._user_id

    @property
    def event_id(self) -> UUID | None:
        return self._event_id

    @property
    def event(self) -> EventSnapshot:
        return self._event

    @property
    def seats(self) -> tuple[BookedSeat, ...]:
        return self._seats

    @property
    def seat_ids(self) -> list[UUID]:
        return [seat.seat_id for seat in self._seats if seat.seat_id is not None]

    @property
    def tickets(self) -> int:
        return len(self._seats)

    @property
    def unit_price(self) -> Decimal:
        return self._unit_price

    @property
    def total_price(self) -> Decimal:
        return self._unit_price * self.tickets

    @property
    def status(self) -> BookingStatus:
        return self._status

    @property
    def booked_at(self) -> datetime:
        return self._booked_at

    @property
    def hold_expires_at(self) -> datetime:
        return self._hold_expires_at

    def is_owned_by(self, user_id: UUID) -> bool:
        return self._user_id == user_id

    def is_hold_expired(self, now: datetime) -> bool:
        return now >= self._hold_expires_at

    def expire(self) -> None:
        self._transition(BookingStatus.PENDING, to=BookingStatus.EXPIRED)

    def confirm(self, now: datetime) -> None:
        """Payment succeeded. Not allowed once the hold has run out, even if not yet cleaned up."""
        if self._status is BookingStatus.PENDING and self.is_hold_expired(now):
            raise HoldExpiredError()
        self._transition(BookingStatus.PENDING, to=BookingStatus.CONFIRMED)

    def fail(self) -> None:
        """Payment declined."""
        self._transition(BookingStatus.PENDING, to=BookingStatus.FAILED)

    def cancel(self, now: datetime, event_starts_at: datetime) -> None:
        """Kata rule: only a confirmed booking, only before the event starts, never twice."""
        if self._status is BookingStatus.CANCELLED:
            raise InvalidBookingStateError("Booking is already cancelled")
        if self._status is not BookingStatus.CONFIRMED:
            raise InvalidBookingStateError(f"Only confirmed bookings can be cancelled (this one is {self._status.value})")
        if now >= event_starts_at:
            raise EventStartedError()
        self._status = BookingStatus.CANCELLED

    def cancel_for_event_removal(self) -> None:
        """The admin deleted the event: active bookings are cancelled whatever the timing."""
        self._transition(BookingStatus.PENDING, BookingStatus.CONFIRMED, to=BookingStatus.CANCELLED)

    def _transition(self, *allowed_from: BookingStatus, to: BookingStatus) -> None:
        if self._status not in allowed_from:
            raise InvalidBookingStateError(f"A {self._status.value} booking cannot become {to.value}")
        self._status = to

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Booking) and other.id == self.id

    def __hash__(self) -> int:
        return hash(self._id)
