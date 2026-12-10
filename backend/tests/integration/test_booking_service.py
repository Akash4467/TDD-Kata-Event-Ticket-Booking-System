"""BookingService.book against real Postgres and Redis, with a controllable clock."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

from app.domain.booking import BookingStatus
from app.domain.errors import (
    EventStartedError,
    NotFoundError,
    SeatUnavailableError,
    ValidationError,
)
from app.domain.event import Category, EventDetails
from app.domain.seat import SeatLabeler, SeatStatus
from app.domain.user import User
from app.services.booking_service import BookingService
from app.services.event_service import EventService
from tests.fakes import FakeSearchIndex, FixedClock

NOW = datetime(2027, 1, 1, 12, 0, tzinfo=UTC)
HOLD = timedelta(minutes=5)


@pytest.fixture
def clock():
    return FixedClock(NOW)


@pytest.fixture
def user(uow):
    user = User.create(email="alice@example.com", password_hash="h")
    with uow:
        uow.users.add(user)
        uow.commit()
    return user


@pytest.fixture
def holds(holds_for, clock):
    return holds_for(clock)


@pytest.fixture
def events(uow, clock, holds):
    return EventService(uow=uow, clock=clock, labeler=SeatLabeler(), index=FakeSearchIndex(), holds=holds)


@pytest.fixture
def service(uow, seat_lock, holds, clock):
    return BookingService(uow=uow, lock=seat_lock, holds=holds, clock=clock, hold_ttl=HOLD)


@pytest.fixture
def event(events):
    details = EventDetails(
        code="ROCK", name="Rock Night", venue="Arena", category=Category.CONCERT,
        starts_at=NOW + timedelta(days=10), ticket_price=Decimal("25.00"),
    )
    return events.create(details, total_seats=5).event


def seat_ids(events, event, *labels):
    by_label = {seat.label: seat.id for seat in events.get(event.id).seats}
    return [by_label[label] for label in labels]


def seat_statuses(events, event):
    return {seat.label: seat.status for seat in events.get(event.id).seats}


# --- happy paths --------------------------------------------------------------

def test_booking_chosen_seats_creates_pending_hold(service, events, event, user):
    booking = service.book(user, event.id, tickets=2, seat_ids=seat_ids(events, event, "A2", "A4"))

    assert booking.status is BookingStatus.PENDING
    assert [s.label for s in booking.seats] == ["A2", "A4"]
    assert booking.total_price == Decimal("50.00")
    assert booking.hold_expires_at == NOW + HOLD
    statuses = seat_statuses(events, event)
    assert statuses["A2"] is SeatStatus.PENDING and statuses["A4"] is SeatStatus.PENDING
    assert events.get(event.id).seats_available == 3


def test_booking_without_seat_choice_picks_first_free_seats(service, event, user):
    booking = service.book(user, event.id, tickets=3)

    assert [s.label for s in booking.seats] == ["A1", "A2", "A3"]


def test_seats_are_locked_in_redis_for_the_hold(service, event, user, redis_client):
    booking = service.book(user, event.id, tickets=1)

    assert redis_client.get(f"lock:seat:{booking.seat_ids[0]}") == str(booking.id)


# --- ticket count rule (seats must not change on failure) ---------------------

@pytest.mark.parametrize("tickets", [0, -1, 6])
def test_invalid_ticket_count_is_rejected_and_nothing_changes(service, events, event, user, tickets):
    with pytest.raises(ValidationError):
        service.book(user, event.id, tickets=tickets)

    assert events.get(event.id).seats_available == 5


def test_chosen_seats_must_match_ticket_count(service, events, event, user):
    with pytest.raises(ValidationError, match="match"):
        service.book(user, event.id, tickets=2, seat_ids=seat_ids(events, event, "A1"))


def test_same_seat_cannot_be_chosen_twice(service, events, event, user):
    seat = seat_ids(events, event, "A1")[0]

    with pytest.raises(ValidationError, match="once"):
        service.book(user, event.id, tickets=2, seat_ids=[seat, seat])


def test_seats_from_another_event_are_rejected(service, events, event, user):
    with pytest.raises(ValidationError, match="this event"):
        service.book(user, event.id, tickets=1, seat_ids=[uuid4()])


# --- conflicts ----------------------------------------------------------------

def test_held_seat_cannot_be_booked_again(service, events, event, user):
    chosen = seat_ids(events, event, "A1")
    service.book(user, event.id, tickets=1, seat_ids=chosen)

    with pytest.raises(SeatUnavailableError):
        service.book(user, event.id, tickets=1, seat_ids=chosen)


def test_seat_locked_in_redis_by_someone_else_is_rejected_and_nothing_changes(
    service, events, event, user, seat_lock
):
    chosen = seat_ids(events, event, "A1", "A2")
    seat_lock.acquire_all(chosen[1:], owner="someone-else", ttl=HOLD)

    with pytest.raises(SeatUnavailableError):
        service.book(user, event.id, tickets=2, seat_ids=chosen)

    assert events.get(event.id).seats_available == 5


def test_started_event_cannot_be_booked(service, event, user, clock):
    clock.advance(timedelta(days=10))

    with pytest.raises(EventStartedError):
        service.book(user, event.id, tickets=1)


def test_missing_event_is_not_found(service, user):
    with pytest.raises(NotFoundError):
        service.book(user, uuid4(), tickets=1)


# --- hold expiry --------------------------------------------------------------

def test_expired_hold_frees_its_seats_for_the_next_booking(service, events, event, user, clock, uow):
    chosen = seat_ids(events, event, "A1")
    first = service.book(user, event.id, tickets=1, seat_ids=chosen)
    clock.advance(HOLD)

    second = service.book(user, event.id, tickets=1, seat_ids=chosen)

    assert second.seats[0].label == "A1"
    with uow:
        assert uow.bookings.get(first.id).status is BookingStatus.EXPIRED


def test_reading_an_event_releases_expired_holds(service, events, event, user, clock):
    service.book(user, event.id, tickets=2)
    assert events.get(event.id).seats_available == 3

    clock.advance(HOLD)

    assert events.get(event.id).seats_available == 5
    assert [s.seats_available for s in events.list_upcoming()] == [5]
