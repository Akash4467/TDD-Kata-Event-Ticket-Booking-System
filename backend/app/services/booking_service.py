"""Booking use cases: hold seats (Redis lock + pending rows), pay, cancel, list."""

from collections.abc import Sequence
from datetime import timedelta
from uuid import UUID

from app.domain.booking import Booking, BookingStatus, TicketCount
from app.domain.errors import (
    EventStartedError,
    ForbiddenError,
    HoldExpiredError,
    InvalidBookingStateError,
    NotFoundError,
    SeatUnavailableError,
    ValidationError,
)
from app.domain.event import Event
from app.domain.seat import Seat
from app.domain.user import User
from app.ports.clock import Clock
from app.ports.payment_gateway import PaymentGateway
from app.ports.seat_lock import SeatLock
from app.ports.unit_of_work import UnitOfWork
from app.services.hold_releaser import HoldReleaser, release_locks_quietly


class BookingService:
    def __init__(
        self,
        uow: UnitOfWork,
        lock: SeatLock,
        holds: HoldReleaser,
        clock: Clock,
        hold_ttl: timedelta,
        payments: PaymentGateway,
    ) -> None:
        self._uow = uow
        self._lock = lock
        self._holds = holds
        self._clock = clock
        self._hold_ttl = hold_ttl
        self._payments = payments

    def book(self, user: User, event_id: UUID, tickets: int, seat_ids: Sequence[UUID] | None = None) -> Booking:
        """Hold seats for 5 minutes as a pending booking. Without seat_ids, the first free seats
        in seat-map order are picked."""
        self._holds.release_expired([event_id])
        now = self._clock.now()

        with self._uow:
            event = self._uow.events.get(event_id)
            if event is None:
                raise NotFoundError("Event not found")
            if event.has_started(now):
                raise EventStartedError()
            available = self._uow.seats.count_available([event_id])[event_id]
            count = TicketCount(tickets, seats_available=available).value
            seats = self._choose_seats(event, count, seat_ids)

        booking = Booking.create_pending(user.id, event, seats, now=now, hold=self._hold_ttl)
        owner = str(booking.id)
        # Redis first (fast, rejects most collisions); the guarded Postgres update below is the
        # real double-booking guard if Redis ever loses a lock.
        if not self._lock.acquire_all(booking.seat_ids, owner=owner, ttl=self._hold_ttl):
            raise SeatUnavailableError()
        try:
            with self._uow:
                self._uow.bookings.add(booking)
                if self._uow.seats.mark_pending(booking.seat_ids, booking.id) != count:
                    raise SeatUnavailableError()
                self._uow.commit()
        except Exception:
            release_locks_quietly(self._lock, booking.seat_ids, owner)
            raise
        return booking

    def pay(self, user: User, booking_id: UUID, token: str) -> Booking:
        """Settle a pending booking: approved -> confirmed and seats booked; declined -> failed and
        seats freed. Paying a settled booking again returns it unchanged (no second charge)."""
        self._holds.release_expired()
        now = self._clock.now()
        with self._uow:
            booking = self._get_own(user, booking_id)
            if booking.status in (BookingStatus.CONFIRMED, BookingStatus.FAILED):
                return booking
            if booking.status is BookingStatus.EXPIRED or booking.is_hold_expired(now):
                raise HoldExpiredError()
            if booking.status is not BookingStatus.PENDING:
                raise InvalidBookingStateError(f"A {booking.status.value} booking cannot be paid")

            if self._payments.charge(booking.id, booking.total_price, token):
                booking.confirm(now)
                self._uow.seats.mark_booked(booking.seat_ids, booking.id)
            else:
                booking.fail()
                self._uow.seats.release(booking.seat_ids, booking.id)
            self._uow.bookings.save(booking)
            self._uow.commit()
        # The DB now records the outcome, so the hold's Redis locks are no longer needed.
        release_locks_quietly(self._lock, booking.seat_ids, str(booking.id))
        return booking

    def cancel(self, user: User, booking_id: UUID) -> Booking:
        """Owner only, confirmed only, before the event starts; the seats become available again."""
        with self._uow:
            booking = self._get_own(user, booking_id)
            event = self._uow.events.get(booking.event_id) if booking.event_id else None
            # The live start time counts: the admin may have moved the event since it was booked.
            starts_at = event.starts_at if event else booking.event.starts_at
            booking.cancel(self._clock.now(), starts_at)
            self._uow.seats.release(booking.seat_ids, booking.id)
            self._uow.bookings.save(booking)
            self._uow.commit()
        return booking

    def list_mine(self, user: User) -> list[Booking]:
        self._holds.release_expired()
        with self._uow:
            return self._uow.bookings.list_for_user(user.id)

    def _get_own(self, user: User, booking_id: UUID) -> Booking:
        """Loads and row-locks the booking, so concurrent pay/cancel/expiry calls queue up."""
        booking = self._uow.bookings.get(booking_id, for_update=True)
        if booking is None:
            raise NotFoundError("Booking not found")
        if not booking.is_owned_by(user.id):
            raise ForbiddenError("You can only manage your own bookings")
        return booking

    def _choose_seats(self, event: Event, count: int, seat_ids: Sequence[UUID] | None) -> list[Seat]:
        if seat_ids is None:
            return self._uow.seats.pick_available(event.id, count)

        if len(set(seat_ids)) != len(seat_ids):
            raise ValidationError("Each seat can only be selected once")
        if len(seat_ids) != count:
            raise ValidationError(
                f"Selected seats ({len(seat_ids)}) must match the number of tickets ({count})"
            )
        found = {seat.id: seat for seat in self._uow.seats.get_many(seat_ids)}
        if len(found) != len(seat_ids) or any(seat.event_id != event.id for seat in found.values()):
            raise ValidationError("Selected seats do not belong to this event")
        seats = [found[seat_id] for seat_id in seat_ids]
        if not all(seat.is_available() for seat in seats):
            raise SeatUnavailableError()
        return seats
