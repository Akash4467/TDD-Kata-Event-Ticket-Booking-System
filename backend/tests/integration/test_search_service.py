"""SearchService: ids come from the index, data and live seat counts from Postgres."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

from app.domain.event import Category, EventDetails
from app.domain.seat import SeatLabeler
from app.ports.search_index import SearchCriteria
from app.services.event_service import EventService
from app.services.search_service import SearchService
from tests.fakes import FakeSearchIndex, FixedClock

NOW = datetime(2027, 1, 1, 12, 0, tzinfo=UTC)


def details(code):
    return EventDetails(
        code=code,
        name="Rock Night",
        venue="Arena",
        category=Category.CONCERT,
        starts_at=NOW + timedelta(days=5),
        ticket_price=Decimal("10"),
    )


@pytest.fixture
def index():
    return FakeSearchIndex()


@pytest.fixture
def events(uow, index, holds_for, seat_lock):
    clock = FixedClock(NOW)
    return EventService(
        uow=uow, clock=clock, labeler=SeatLabeler(), index=index, holds=holds_for(clock), lock=seat_lock
    )


@pytest.fixture
def service(uow, index, holds_for):
    clock = FixedClock(NOW)
    return SearchService(index=index, uow=uow, clock=clock, holds=holds_for(clock))


def test_returns_events_in_index_order_with_live_seat_counts(service, events, index):
    first = events.create(details("ONE"), total_seats=3).event
    second = events.create(details("TWO"), total_seats=7).event
    index.results = [second.id, first.id]

    results = service.search(SearchCriteria(query="rock"))

    assert [(r.event.code, r.seats_available) for r in results] == [("TWO", 7), ("ONE", 3)]


def test_ids_missing_from_postgres_are_skipped(service, events, index):
    kept = events.create(details("ONE"), total_seats=1).event
    index.results = [uuid4(), kept.id]

    assert [r.event.id for r in service.search(SearchCriteria())] == [kept.id]


def test_no_matches_returns_empty_list(service, index):
    index.results = []

    assert service.search(SearchCriteria(query="nothing")) == []
