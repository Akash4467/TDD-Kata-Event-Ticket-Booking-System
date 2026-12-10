"""Repository ports: collection-like access to aggregates, with no persistence details."""

from abc import ABC, abstractmethod
from collections.abc import Iterable
from datetime import datetime
from uuid import UUID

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
