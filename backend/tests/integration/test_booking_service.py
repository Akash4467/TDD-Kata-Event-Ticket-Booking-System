"""BookingService.book against real Postgres and Redis, with a controllable clock."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

from app.adapters.payments.demo_gateway import DemoPaymentGateway
from app.domain.booking import BookingStatus
from app.domain.errors import (
    EventStartedError,
    ForbiddenError,
    HoldExpiredError,
    InvalidBookingStateError,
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
def other_user(uow):
    user = User.create(email="bob@example.com", password_hash="h")
    with uow:
        uow.users.add(user)
        uow.commit()
    return user


@pytest.fixture
def holds(holds_for, clock):
    return holds_for(clock)


@pytest.fixture
def index():
    return FakeSearchIndex()


@pytest.fixture
def events(uow, clock, holds, index, seat_lock):
    return EventService(
        uow=uow, clock=clock, labeler=SeatLabeler(), index=index, holds=holds, lock=seat_lock
    )


@pytest.fixture
def service(uow, seat_lock, holds, clock):
    return BookingService(
        uow=uow, lock=seat_lock, holds=holds, clock=clock, hold_ttl=HOLD, payments=DemoPaymentGateway()
    )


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


# --- pay ----------------------------------------------------------------------

def test_successful_payment_confirms_booking_and_books_seats(service, events, event, user, redis_client):
    held = service.book(user, event.id, tickets=2)

    paid = service.pay(user, held.id, token="success")

    assert paid.status is BookingStatus.CONFIRMED
    assert [seat_statuses(events, event)[l] for l in ("A1", "A2")] == [SeatStatus.BOOKED] * 2
    assert events.get(event.id).seats_available == 3
    assert redis_client.get(f"lock:seat:{held.seat_ids[0]}") is None


def test_declined_payment_fails_booking_and_frees_seats(service, events, event, user, redis_client):
    held = service.book(user, event.id, tickets=2)

    paid = service.pay(user, held.id, token="declined")

    assert paid.status is BookingStatus.FAILED
    assert events.get(event.id).seats_available == 5
    assert redis_client.get(f"lock:seat:{held.seat_ids[0]}") is None


@pytest.mark.parametrize(("token", "status"), [("success", "confirmed"), ("declined", "failed")])
def test_paying_again_is_idempotent(service, events, event, user, token, status):
    held = service.book(user, event.id, tickets=1)
    service.pay(user, held.id, token=token)

    again = service.pay(user, held.id, token="success")

    assert again.status.value == status
    assert events.get(event.id).seats_available == (4 if status == "confirmed" else 5)


def test_paying_after_hold_expired_is_rejected_and_seats_freed(service, events, event, user, clock, uow):
    held = service.book(user, event.id, tickets=1)
    clock.advance(HOLD)

    with pytest.raises(HoldExpiredError):
        service.pay(user, held.id, token="success")

    with uow:
        assert uow.bookings.get(held.id).status is BookingStatus.EXPIRED
    assert events.get(event.id).seats_available == 5


def test_cannot_pay_someone_elses_booking(service, event, user, other_user):
    held = service.book(user, event.id, tickets=1)

    with pytest.raises(ForbiddenError):
        service.pay(other_user, held.id, token="success")


def test_paying_missing_booking_is_not_found(service, user):
    with pytest.raises(NotFoundError):
        service.pay(user, uuid4(), token="success")


# --- cancel -------------------------------------------------------------------

def confirmed(service, user, event, tickets=2):
    return service.pay(user, service.book(user, event.id, tickets=tickets).id, token="success")


def test_cancel_returns_tickets_to_seats_available(service, events, event, user):
    booking = confirmed(service, user, event)

    cancelled = service.cancel(user, booking.id)

    assert cancelled.status is BookingStatus.CANCELLED
    assert events.get(event.id).seats_available == 5
    assert set(seat_statuses(events, event).values()) == {SeatStatus.AVAILABLE}


def test_cannot_cancel_twice(service, events, event, user):
    booking = confirmed(service, user, event)
    service.cancel(user, booking.id)

    with pytest.raises(InvalidBookingStateError, match="already cancelled"):
        service.cancel(user, booking.id)

    assert events.get(event.id).seats_available == 5


def test_only_owner_can_cancel(service, events, event, user, other_user):
    booking = confirmed(service, user, event)

    with pytest.raises(ForbiddenError):
        service.cancel(other_user, booking.id)

    assert events.get(event.id).seats_available == 3


def test_pending_booking_cannot_be_cancelled(service, event, user):
    held = service.book(user, event.id, tickets=1)

    with pytest.raises(InvalidBookingStateError, match="Only confirmed"):
        service.cancel(user, held.id)


def test_cannot_cancel_after_event_started(service, event, user, clock):
    booking = confirmed(service, user, event)
    clock.advance(timedelta(days=10))

    with pytest.raises(EventStartedError):
        service.cancel(user, booking.id)


def test_cancel_uses_the_events_current_start_time(service, events, event, user, clock):
    booking = confirmed(service, user, event)
    events.update(event.id, EventDetails(**{**event.details.__dict__, "starts_at": NOW + timedelta(hours=1)}))
    clock.advance(timedelta(hours=2))

    with pytest.raises(EventStartedError):
        service.cancel(user, booking.id)


# --- my bookings ----------------------------------------------------------------

def test_list_mine_shows_only_own_bookings_newest_first(service, event, user, other_user, clock):
    first = confirmed(service, user, event, tickets=1)
    clock.advance(timedelta(minutes=1))
    second = service.book(user, event.id, tickets=1)
    service.book(other_user, event.id, tickets=1)

    assert [b.id for b in service.list_mine(user)] == [second.id, first.id]


def test_list_mine_shows_abandoned_holds_as_expired(service, event, user, clock):
    service.book(user, event.id, tickets=1)
    clock.advance(HOLD)

    assert [b.status for b in service.list_mine(user)] == [BookingStatus.EXPIRED]


# --- admin deletes the event ------------------------------------------------------

def test_deleting_event_cancels_active_bookings_and_keeps_them_listed(
    service, events, event, user, other_user, index, redis_client
):
    pending = service.book(user, event.id, tickets=1)
    confirmed_booking = confirmed(service, user, event, tickets=1)
    service.pay(other_user, service.book(other_user, event.id, tickets=1).id, token="declined")

    events.delete(event.id)

    mine = {b.id: b for b in service.list_mine(user)}
    assert mine[pending.id].status is BookingStatus.CANCELLED
    assert mine[confirmed_booking.id].status is BookingStatus.CANCELLED
    assert mine[pending.id].event.name == "Rock Night"
    assert [s.label for s in mine[pending.id].seats] == [s.label for s in pending.seats]
    assert service.list_mine(other_user)[0].status is BookingStatus.FAILED
    assert redis_client.get(f"lock:seat:{pending.seat_ids[0]}") is None
    assert index.removed == [event.id]
    with pytest.raises(NotFoundError):
        events.get(event.id)


def test_deleting_missing_event_is_not_found(events):
    with pytest.raises(NotFoundError):
        events.delete(uuid4())


def test_paying_a_hold_cancelled_by_event_deletion_is_rejected(service, events, event, user):
    held = service.book(user, event.id, tickets=1)
    events.delete(event.id)

    with pytest.raises(InvalidBookingStateError, match="cancelled booking cannot be paid"):
        service.pay(user, held.id, token="success")
