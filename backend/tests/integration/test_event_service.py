"""EventService use cases against real Postgres (time fixed with a fake Clock)."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

from app.domain.errors import DuplicateEventCodeError, NotFoundError, ValidationError
from app.domain.event import Category, EventDetails
from app.domain.seat import SeatLabeler
from app.services.event_service import EventService
from tests.fakes import FakeSearchIndex, FixedClock

NOW = datetime(2027, 1, 1, 12, 0, tzinfo=UTC)


def details(code="ROCK-27", starts_at=NOW + timedelta(days=30), **overrides) -> EventDetails:
    values = dict(
        code=code,
        name="Rock Night",
        venue="Arena",
        category=Category.CONCERT,
        starts_at=starts_at,
        ticket_price=Decimal("49.99"),
    )
    return EventDetails(**{**values, **overrides})


@pytest.fixture
def index():
    return FakeSearchIndex()


@pytest.fixture
def service(uow, index, holds_for, seat_lock):
    clock = FixedClock(NOW)
    return EventService(
        uow=uow, clock=clock, labeler=SeatLabeler(), index=index, holds=holds_for(clock), lock=seat_lock
    )


# --- search index sync ------------------------------------------------------

def test_create_indexes_the_new_event(service, index):
    event = service.create(details(), total_seats=1).event

    assert [e.id for e in index.upserted] == [event.id]


def test_update_reindexes_with_new_details(service, index):
    event_id = service.create(details(), total_seats=1).event.id

    service.update(event_id, details(name="Renamed"))

    assert index.upserted[-1].name == "Renamed"


def test_failed_create_does_not_touch_the_index(service, index):
    service.create(details(), total_seats=1)

    with pytest.raises(DuplicateEventCodeError):
        service.create(details(), total_seats=1)

    assert len(index.upserted) == 1


# --- create -----------------------------------------------------------------

def test_create_adds_event_with_labelled_available_seats(service):
    summary = service.create(details(), total_seats=12)

    assert summary.event.code == "ROCK-27"
    assert summary.seats_available == 12
    detail = service.get(summary.event.id)
    assert [s.label for s in detail.seats] == [f"A{n}" for n in range(1, 11)] + ["B1", "B2"]


def test_create_rejects_duplicate_code(service):
    service.create(details(), total_seats=1)

    with pytest.raises(DuplicateEventCodeError, match="ROCK-27"):
        service.create(details(code="rock-27"), total_seats=1)


def test_create_rejects_event_in_the_past(service):
    with pytest.raises(ValidationError, match="future"):
        service.create(details(starts_at=NOW - timedelta(minutes=1)), total_seats=1)


def test_create_requires_at_least_one_seat(service):
    with pytest.raises(ValidationError):
        service.create(details(), total_seats=0)


# --- update -----------------------------------------------------------------

def test_update_changes_details_and_keeps_seats(service):
    event_id = service.create(details(), total_seats=3).event.id

    summary = service.update(event_id, details(code="ROCK-27", name="Rock Night II", ticket_price=Decimal("60")))

    assert summary.event.name == "Rock Night II"
    assert summary.event.ticket_price == Decimal("60")
    assert summary.seats_available == 3


def test_update_to_another_events_code_is_rejected(service):
    service.create(details(code="ROCK-27"), total_seats=1)
    jazz_id = service.create(details(code="JAZZ-27"), total_seats=1).event.id

    with pytest.raises(DuplicateEventCodeError):
        service.update(jazz_id, details(code="ROCK-27"))


def test_update_missing_event_is_not_found(service):
    with pytest.raises(NotFoundError):
        service.update(uuid4(), details())


def test_update_cannot_move_start_into_the_past(service):
    event_id = service.create(details(), total_seats=1).event.id

    with pytest.raises(ValidationError, match="future"):
        service.update(event_id, details(starts_at=NOW - timedelta(days=1)))


# --- read -------------------------------------------------------------------

def test_list_upcoming_includes_seat_counts_soonest_first(service):
    service.create(details(code="LATER", starts_at=NOW + timedelta(days=9)), total_seats=2)
    service.create(details(code="SOONER", starts_at=NOW + timedelta(days=1)), total_seats=5)

    upcoming = service.list_upcoming()

    assert [(s.event.code, s.seats_available) for s in upcoming] == [("SOONER", 5), ("LATER", 2)]


def test_get_missing_event_is_not_found(service):
    with pytest.raises(NotFoundError):
        service.get(uuid4())


# --- add seats --------------------------------------------------------------

def test_add_seats_continues_labels_from_last_seat(service):
    event_id = service.create(details(), total_seats=8).event.id

    summary = service.add_seats(event_id, 4)

    assert summary.seats_available == 12
    labels = [s.label for s in service.get(event_id).seats]
    assert labels[-4:] == ["A9", "A10", "B1", "B2"]


def test_add_seats_to_missing_event_is_not_found(service):
    with pytest.raises(NotFoundError):
        service.add_seats(uuid4(), 5)


def test_add_seats_requires_positive_count(service):
    event_id = service.create(details(), total_seats=1).event.id

    with pytest.raises(ValidationError):
        service.add_seats(event_id, 0)
