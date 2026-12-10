"""Event search: the index finds matching ids, Postgres supplies the data and live seat counts."""

from app.ports.clock import Clock
from app.ports.search_index import SearchCriteria, SearchIndex
from app.ports.unit_of_work import UnitOfWork
from app.services.event_service import EventSummary
from app.services.hold_releaser import HoldReleaser


class SearchService:
    def __init__(self, index: SearchIndex, uow: UnitOfWork, clock: Clock, holds: HoldReleaser) -> None:
        self._index = index
        self._uow = uow
        self._clock = clock
        self._holds = holds

    def search(self, criteria: SearchCriteria) -> list[EventSummary]:
        ids = self._index.search(criteria, now=self._clock.now())
        if not ids:
            return []
        self._holds.release_expired(ids)
        with self._uow:
            # Ids the index still has but Postgres doesn't (stale index) are dropped here.
            events = self._uow.events.get_many(ids)
            counts = self._uow.seats.count_available(event.id for event in events)
        return [EventSummary(event, counts[event.id]) for event in events]
