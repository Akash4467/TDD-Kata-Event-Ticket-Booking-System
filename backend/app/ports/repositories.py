"""Repository ports: collection-like access to aggregates, with no persistence details."""

from abc import ABC, abstractmethod
from collections.abc import Iterable
from datetime import datetime
from uuid import UUID

from app.domain.booking import Booking
from app.domain.event import Event
from app.domain.seat import Position, Seat
from app.domain.user import User


class UserRepository(ABC):
    @abstractmethod
    def add(self, user: User) -> None:
        """Raises DuplicateEmailError if the email is taken."""

    @abstractmethod
    def get(self, user_id: UUID) -> User | None: ...

    @abstractmethod
    def get_by_email(self, email: str) -> User | None:
        """`email` must already be normalized (see User.normalize_email)."""


class EventRepository(ABC):
    @abstractmethod
    def add(self, event: Event) -> None:
        """Raises DuplicateEventCodeError if the code is taken."""

    @abstractmethod
    def get(self, event_id: UUID, for_update: bool = False) -> Event | None:
        """for_update locks the event row until the transaction ends."""

    @abstractmethod
    def get_by_code(self, code: str) -> Event | None: ...

    @abstractmethod
    def get_many(self, event_ids: list[UUID]) -> list[Event]:
        """Events in the order of `event_ids`; ids that don't exist are skipped."""

    @abstractmethod
    def save(self, event: Event) -> None:
        """Persists changed details. Raises DuplicateEventCodeError if the new code is taken."""

    @abstractmethod
    def delete(self, event_id: UUID) -> None:
        """Removes the event and its seats; bookings stay, detached, with their snapshots."""

    @abstractmethod
    def list_all(self) -> list[Event]: ...

    @abstractmethod
    def list_upcoming(self, now: datetime) -> list[Event]:
        """Events starting after `now`, soonest first."""


class SeatRepository(ABC):
    @abstractmethod
    def add_many(self, seats: Iterable[Seat]) -> None: ...

    @abstractmethod
    def list_for_event(self, event_id: UUID) -> list[Seat]:
        """Seats in seat-map order: A1..A10, B1.., Z10, AA1.."""

    @abstractmethod
    def count_available(self, event_ids: Iterable[UUID]) -> dict[UUID, int]:
        """Available seats per event; events with none map to 0."""

    @abstractmethod
    def last_position(self, event_id: UUID) -> Position | None:
        """Position of the last seat in seat-map order, or None if the event has no seats."""

    @abstractmethod
    def get_many(self, seat_ids: Iterable[UUID]) -> list[Seat]:
        """The seats that exist among `seat_ids` (any order)."""

    @abstractmethod
    def pick_available(self, event_id: UUID, count: int) -> list[Seat]:
        """Up to `count` available seats, first in seat-map order."""

    @abstractmethod
    def mark_pending(self, seat_ids: Iterable[UUID], booking_id: UUID) -> int:
        """Hold seats for a booking, but only those still available. Returns how many were taken;
        less than requested means someone else got a seat first (the double-booking guard)."""

    @abstractmethod
    def mark_booked(self, seat_ids: Iterable[UUID], booking_id: UUID) -> None:
        """Payment succeeded: seats held by this booking become booked."""

    @abstractmethod
    def release(self, seat_ids: Iterable[UUID], booking_id: UUID) -> None:
        """Make seats held by this booking available again. Seats now held by another booking
        are left alone."""


class BookingRepository(ABC):
    @abstractmethod
    def add(self, booking: Booking) -> None: ...

    @abstractmethod
    def get(self, booking_id: UUID, for_update: bool = False) -> Booking | None:
        """for_update locks the booking row until the transaction ends."""

    @abstractmethod
    def save(self, booking: Booking) -> None:
        """Persists a status change."""

    @abstractmethod
    def list_active_for_event(self, event_id: UUID) -> list[Booking]:
        """Pending and confirmed bookings for the event, locked for update."""

    @abstractmethod
    def list_for_user(self, user_id: UUID) -> list[Booking]:
        """The user's bookings, newest first."""

    @abstractmethod
    def list_expired_holds(self, now: datetime, event_ids: Iterable[UUID] | None = None) -> list[Booking]:
        """Pending bookings whose hold ended at or before `now`, locked for update.
        Rows another transaction is already handling are skipped, not waited for."""
