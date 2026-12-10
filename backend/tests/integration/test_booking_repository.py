"""Booking repository and the seat-status queries booking relies on, against real Postgres."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

from app.domain.booking import Booking, BookingStatus
from app.domain.event import Category, Event, EventDetails
from app.domain.seat import Seat, SeatStatus
from app.domain.user import User

NOW = datetime(2027, 1, 1, 12, 0, tzinfo=UTC)
HOLD = timedelta(minutes=5)


@pytest.fixture
def user(uow):
    user = User.create(email="alice@example.com", password_hash="h")
    with uow:
        uow.users.add(user)
        uow.commit()
    return user


def make_event(uow, code="ROCK", seats=5):
    event = Event.create(
        EventDetails(
            code=code, name="Rock Night", venue="Arena", category=Category.CONCERT,
            starts_at=NOW + timedelta(days=10), ticket_price=Decimal("25.00"),
        )
    )
    with uow:
        uow.events.add(event)
        uow.seats.add_many(Seat.create(event.id, "A", n) for n in range(1, seats + 1))
        uow.commit()
    with uow:
        return event, uow.seats.list_for_event(event.id)


def hold(uow, user, event, seats, now=NOW):
    """Persist a pending booking the way BookingService does."""
    booking = Booking.create_pending(user.id, event, seats, now=now, hold=HOLD)
    with uow:
        uow.bookings.add(booking)
        assert uow.seats.mark_pending([s.id for s in seats], booking.id) == len(seats)
        uow.commit()
    return booking


def statuses(uow, event):
    with uow:
        return {seat.label: seat.status for seat in uow.seats.list_for_event(event.id)}


# --- bookings ---------------------------------------------------------------

def test_added_booking_loads_with_snapshots_seats_and_prices(uow, user):
    event, seats = make_event(uow)
    booking = hold(uow, user, event, seats[:2])

    with uow:
        loaded = uow.bookings.get(booking.id)

    assert loaded == booking
    assert loaded.user_id == user.id
    assert loaded.event_id == event.id
    assert loaded.event == booking.event
    assert [s.label for s in loaded.seats] == ["A1", "A2"]
    assert loaded.seat_ids == [seats[0].id, seats[1].id]
    assert loaded.unit_price == Decimal("25.00")
    assert loaded.total_price == Decimal("50.00")
    assert loaded.status is BookingStatus.PENDING
    assert loaded.booked_at == NOW
    assert loaded.hold_expires_at == NOW + HOLD


def test_missing_booking_returns_none(uow):
    with uow:
        assert uow.bookings.get(uuid4()) is None


def test_save_persists_status(uow, user):
    event, seats = make_event(uow)
    booking = hold(uow, user, event, seats[:1])

    with uow:
        loaded = uow.bookings.get(booking.id, for_update=True)
        loaded.expire()
        uow.bookings.save(loaded)
        uow.commit()

    with uow:
        assert uow.bookings.get(booking.id).status is BookingStatus.EXPIRED


def test_list_expired_holds_only_returns_pending_past_deadline_for_given_events(uow, user):
    event, seats = make_event(uow)
    other, other_seats = make_event(uow, code="OTHER")
    old = hold(uow, user, event, seats[:1], now=NOW - HOLD)        # expired exactly now
    fresh = hold(uow, user, event, seats[1:2], now=NOW)            # still held
    elsewhere = hold(uow, user, other, other_seats[:1], now=NOW - HOLD)

    with uow:
        for_event = uow.bookings.list_expired_holds(NOW, event_ids=[event.id])
        everywhere = uow.bookings.list_expired_holds(NOW)

    assert [b.id for b in for_event] == [old.id]
    assert {b.id for b in everywhere} == {old.id, elsewhere.id}
    assert fresh.id not in {b.id for b in everywhere}


# --- seats --------------------------------------------------------------------

def test_mark_pending_only_takes_available_seats(uow, user):
    event, seats = make_event(uow)
    first = hold(uow, user, event, seats[:1])
    second = Booking.create_pending(user.id, event, seats[:2], now=NOW, hold=HOLD)

    with uow:
        uow.bookings.add(second)
        updated = uow.seats.mark_pending([seats[0].id, seats[1].id], second.id)

    assert updated == 1  # A1 already pending for `first`
    assert statuses(uow, event)["A1"] is SeatStatus.PENDING
    assert first.status is BookingStatus.PENDING


def test_pending_seats_are_not_counted_as_available(uow, user):
    event, seats = make_event(uow, seats=5)
    hold(uow, user, event, seats[:2])

    with uow:
        assert uow.seats.count_available([event.id]) == {event.id: 3}


def test_pick_available_takes_first_free_seats_in_map_order(uow, user):
    event, seats = make_event(uow, seats=5)
    hold(uow, user, event, [seats[0], seats[2]])  # A1, A3 taken

    with uow:
        picked = uow.seats.pick_available(event.id, 2)

    assert [s.label for s in picked] == ["A2", "A4"]


def test_get_many_returns_requested_seats(uow):
    event, seats = make_event(uow)

    with uow:
        loaded = uow.seats.get_many([seats[3].id, seats[1].id, uuid4()])

    assert sorted(s.label for s in loaded) == ["A2", "A4"]


def test_release_makes_seats_available_again(uow, user):
    event, seats = make_event(uow)
    booking = hold(uow, user, event, seats[:2])

    with uow:
        uow.seats.release(booking.seat_ids, booking.id)
        uow.commit()

    assert set(statuses(uow, event).values()) == {SeatStatus.AVAILABLE}


def test_release_leaves_seats_held_by_another_booking(uow, user):
    event, seats = make_event(uow)
    booking = hold(uow, user, event, seats[:1])

    with uow:
        uow.seats.release(booking.seat_ids, uuid4())  # wrong booking
        uow.commit()

    assert statuses(uow, event)["A1"] is SeatStatus.PENDING


def test_list_for_user_returns_own_bookings_newest_first(uow, user):
    event, seats = make_event(uow)
    other_user = User.create(email="bob@example.com", password_hash="h")
    with uow:
        uow.users.add(other_user)
        uow.commit()
    older = hold(uow, user, event, seats[:1], now=NOW - timedelta(hours=1))
    newer = hold(uow, user, event, seats[1:3], now=NOW)
    hold(uow, other_user, event, seats[3:4])

    with uow:
        mine = uow.bookings.list_for_user(user.id)

    assert [b.id for b in mine] == [newer.id, older.id]
    assert [s.label for s in mine[0].seats] == ["A2", "A3"]


def test_mark_booked_turns_held_seats_booked(uow, user):
    event, seats = make_event(uow)
    booking = hold(uow, user, event, seats[:2])

    with uow:
        uow.seats.mark_booked(booking.seat_ids, booking.id)
        uow.commit()

    assert [statuses(uow, event)[label] for label in ("A1", "A2", "A3")] == [
        SeatStatus.BOOKED, SeatStatus.BOOKED, SeatStatus.AVAILABLE,
    ]


# --- event deletion ---------------------------------------------------------------

def test_list_active_for_event_returns_pending_and_confirmed_only(uow, user):
    event, seats = make_event(uow)
    other, other_seats = make_event(uow, code="OTHER")
    pending = hold(uow, user, event, seats[:1])
    confirmed = hold(uow, user, event, seats[1:2])
    failed = hold(uow, user, event, seats[2:3])
    hold(uow, user, other, other_seats[:1])
    with uow:
        for booking, settle in ((confirmed, lambda b: b.confirm(NOW)), (failed, lambda b: b.fail())):
            loaded = uow.bookings.get(booking.id)
            settle(loaded)
            uow.bookings.save(loaded)
        uow.commit()

    with uow:
        active = uow.bookings.list_active_for_event(event.id)

    assert {b.id for b in active} == {pending.id, confirmed.id}


def test_deleting_event_removes_seats_but_bookings_keep_their_snapshot(uow, user):
    event, seats = make_event(uow)
    booking = hold(uow, user, event, seats[:2])

    with uow:
        uow.events.delete(event.id)
        uow.commit()

    with uow:
        assert uow.events.get(event.id) is None
        assert uow.seats.list_for_event(event.id) == []
        kept = uow.bookings.get(booking.id)
    assert kept.event_id is None
    assert kept.event.name == "Rock Night"
    assert [s.label for s in kept.seats] == ["A1", "A2"]
    assert kept.seat_ids == []
