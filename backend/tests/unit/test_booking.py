"""Booking entity: a pending hold with price and event snapshots."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

from app.domain.booking import BookedSeat, Booking, BookingStatus, EventSnapshot
from app.domain.errors import EventStartedError, HoldExpiredError, InvalidBookingStateError
from app.domain.event import Category, Event, EventDetails
from app.domain.seat import Seat

NOW = datetime(2027, 1, 1, 12, 0, tzinfo=UTC)
HOLD = timedelta(minutes=5)


@pytest.fixture
def event():
    return Event.create(
        EventDetails(
            code="ROCK-27",
            name="Rock Night",
            venue="Arena",
            category=Category.CONCERT,
            starts_at=NOW + timedelta(days=10),
            ticket_price=Decimal("49.99"),
        )
    )


@pytest.fixture
def booking(event):
    seats = [Seat.create(event.id, "A", 1), Seat.create(event.id, "A", 2)]
    return Booking.create_pending(user_id=uuid4(), event=event, seats=seats, now=NOW, hold=HOLD)


def test_pending_booking_records_tickets_price_and_hold(booking, event):
    assert booking.status is BookingStatus.PENDING
    assert booking.tickets == 2
    assert booking.unit_price == Decimal("49.99")
    assert booking.total_price == Decimal("99.98")
    assert booking.booked_at == NOW
    assert booking.hold_expires_at == NOW + HOLD
    assert booking.event_id == event.id


def test_booking_keeps_event_and_seat_snapshots(booking, event):
    assert booking.event == EventSnapshot(
        code="ROCK-27", name="Rock Night", venue="Arena", starts_at=event.starts_at
    )
    assert [seat.label for seat in booking.seats] == ["A1", "A2"]
    assert all(isinstance(seat, BookedSeat) for seat in booking.seats)
    assert booking.seat_ids == [seat.seat_id for seat in booking.seats]


def test_price_snapshot_ignores_later_price_changes(booking, event):
    event.update_details(EventDetails(**{**event.details.__dict__, "ticket_price": Decimal("99")}))

    assert booking.unit_price == Decimal("49.99")


def test_hold_expires_at_its_deadline(booking):
    assert not booking.is_hold_expired(NOW + HOLD - timedelta(seconds=1))
    assert booking.is_hold_expired(NOW + HOLD)


def test_expire_moves_pending_to_expired(booking):
    booking.expire()

    assert booking.status is BookingStatus.EXPIRED


def test_expire_only_from_pending(booking):
    booking.expire()

    with pytest.raises(InvalidBookingStateError):
        booking.expire()


def test_is_owned_by(booking):
    assert booking.is_owned_by(booking.user_id)
    assert not booking.is_owned_by(uuid4())


# --- payment ------------------------------------------------------------------

def test_confirm_moves_pending_to_confirmed(booking):
    booking.confirm(now=NOW)

    assert booking.status is BookingStatus.CONFIRMED


def test_confirm_after_hold_expired_is_rejected(booking):
    with pytest.raises(HoldExpiredError):
        booking.confirm(now=NOW + HOLD)

    assert booking.status is BookingStatus.PENDING


def test_fail_moves_pending_to_failed(booking):
    booking.fail()

    assert booking.status is BookingStatus.FAILED


@pytest.mark.parametrize("settle", ["confirm", "fail"])
def test_settled_booking_cannot_be_paid_again(booking, settle):
    getattr(booking, settle)(**({"now": NOW} if settle == "confirm" else {}))

    with pytest.raises(InvalidBookingStateError):
        booking.fail()


# --- cancel -------------------------------------------------------------------

def test_cancel_confirmed_booking_before_event_starts(booking, event):
    booking.confirm(now=NOW)

    booking.cancel(now=NOW, event_starts_at=event.starts_at)

    assert booking.status is BookingStatus.CANCELLED


def test_cannot_cancel_twice(booking, event):
    booking.confirm(now=NOW)
    booking.cancel(now=NOW, event_starts_at=event.starts_at)

    with pytest.raises(InvalidBookingStateError, match="already cancelled"):
        booking.cancel(now=NOW, event_starts_at=event.starts_at)


def test_only_confirmed_bookings_can_be_cancelled(booking, event):
    with pytest.raises(InvalidBookingStateError, match="Only confirmed"):
        booking.cancel(now=NOW, event_starts_at=event.starts_at)


def test_cannot_cancel_once_event_started(booking, event):
    booking.confirm(now=NOW)

    with pytest.raises(EventStartedError):
        booking.cancel(now=event.starts_at, event_starts_at=event.starts_at)

    assert booking.status is BookingStatus.CONFIRMED


# --- event removed by admin -----------------------------------------------------

@pytest.mark.parametrize("confirm_first", [False, True])
def test_event_removal_cancels_pending_and_confirmed_bookings(booking, confirm_first):
    if confirm_first:
        booking.confirm(now=NOW)

    booking.cancel_for_event_removal()

    assert booking.status is BookingStatus.CANCELLED


def test_event_removal_leaves_settled_bookings_alone(booking):
    booking.fail()

    with pytest.raises(InvalidBookingStateError):
        booking.cancel_for_event_removal()
