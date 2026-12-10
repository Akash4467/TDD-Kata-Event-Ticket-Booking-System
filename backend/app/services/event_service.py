"""Event management (admin) and event browsing (users)."""

from dataclasses import dataclass
from uuid import UUID

from app.domain.errors import DuplicateEventCodeError, NotFoundError, ValidationError
from app.domain.event import Event, EventDetails
from app.domain.seat import Seat, SeatLabeler
from app.ports.clock import Clock
from app.ports.search_index import SearchIndex
from app.ports.seat_lock import SeatLock
from app.ports.unit_of_work import UnitOfWork
from app.services.hold_releaser import HoldReleaser, release_locks_quietly


@dataclass(frozen=True)
class EventSummary:
    event: Event
    seats_available: int


@dataclass(frozen=True)
class EventDetail:
    event: Event
    seats: list[Seat]

    @property
    def seats_available(self) -> int:
        return sum(seat.is_available() for seat in self.seats)


class EventService:
    def __init__(
        self,
        uow: UnitOfWork,
        clock: Clock,
        labeler: SeatLabeler,
        index: SearchIndex,
        holds: HoldReleaser,
        lock: SeatLock,
    ) -> None:
        self._uow = uow
        self._clock = clock
        self._labeler = labeler
        self._index = index
        self._holds = holds
        self._lock = lock

    def create(self, details: EventDetails, total_seats: int) -> EventSummary:
        self._require_future(details)
        positions = self._labeler.next_positions(last=None, count=total_seats)
        event = Event.create(details)
        with self._uow:
            self._require_unique_code(details.code, event.id)
            self._uow.events.add(event)
            self._uow.seats.add_many(Seat.create(event.id, row, number) for row, number in positions)
            self._uow.commit()
        # Index only after the commit, so search never shows an event Postgres doesn't have.
        self._index.upsert(event)
        return EventSummary(event, seats_available=total_seats)

    def update(self, event_id: UUID, details: EventDetails) -> EventSummary:
        with self._uow:
            event = self._get_or_404(event_id, for_update=True)
            if details.starts_at != event.starts_at:
                self._require_future(details)
            self._require_unique_code(details.code, event.id)
            event.update_details(details)
            self._uow.events.save(event)
            available = self._uow.seats.count_available([event.id])[event.id]
            self._uow.commit()
        self._index.upsert(event)
        return EventSummary(event, available)

    def delete(self, event_id: UUID) -> None:
        """One transaction: cancel the event's pending and confirmed bookings, then delete the
        event and its seats. Bookings keep their event and seat snapshots for My Bookings."""
        with self._uow:
            self._get_or_404(event_id, for_update=True)
            cancelled = self._uow.bookings.list_active_for_event(event_id)
            for booking in cancelled:
                booking.cancel_for_event_removal()
                self._uow.bookings.save(booking)
            # Seat ids are read before the delete nulls them out.
            held = [(booking.seat_ids, str(booking.id)) for booking in cancelled]
            self._uow.events.delete(event_id)
            self._uow.commit()
        for seat_ids, owner in held:
            release_locks_quietly(self._lock, seat_ids, owner)
        self._index.remove(event_id)

    def list_upcoming(self) -> list[EventSummary]:
        self._holds.release_expired()
        with self._uow:
            events = self._uow.events.list_upcoming(self._clock.now())
            counts = self._uow.seats.count_available(event.id for event in events)
        return [EventSummary(event, counts[event.id]) for event in events]

    def get(self, event_id: UUID) -> EventDetail:
        self._holds.release_expired([event_id])
        with self._uow:
            event = self._get_or_404(event_id)
            return EventDetail(event, self._uow.seats.list_for_event(event_id))

    def add_seats(self, event_id: UUID, count: int) -> EventSummary:
        with self._uow:
            # Row lock serializes concurrent add-seats so they can't hand out the same labels.
            event = self._get_or_404(event_id, for_update=True)
            positions = self._labeler.next_positions(self._uow.seats.last_position(event_id), count)
            self._uow.seats.add_many(Seat.create(event_id, row, number) for row, number in positions)
            available = self._uow.seats.count_available([event_id])[event_id]
            self._uow.commit()
        return EventSummary(event, available)

    def reindex(self) -> int:
        """Rebuild the search index from Postgres; repairs any drift. Returns events indexed."""
        with self._uow:
            events = self._uow.events.list_all()
        return self._index.rebuild(events)

    def _get_or_404(self, event_id: UUID, for_update: bool = False) -> Event:
        event = self._uow.events.get(event_id, for_update=for_update)
        if event is None:
            raise NotFoundError("Event not found")
        return event

    def _require_unique_code(self, code: str, event_id: UUID) -> None:
        existing = self._uow.events.get_by_code(code)
        if existing is not None and existing.id != event_id:
            raise DuplicateEventCodeError(code)

    def _require_future(self, details: EventDetails) -> None:
        if details.starts_at <= self._clock.now():
            raise ValidationError("Event must start in the future")
