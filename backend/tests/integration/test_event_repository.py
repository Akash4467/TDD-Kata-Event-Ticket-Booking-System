"""Event and seat repositories against real Postgres."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

from app.domain.errors import DuplicateEventCodeError
from app.domain.event import Category, Event, EventDetails
from app.domain.seat import Seat, SeatStatus

NOW = datetime(2027, 1, 1, 12, 0, tzinfo=UTC)


def make_event(code="ROCK-27", starts_at=NOW + timedelta(days=30), **overrides) -> Event:
    values = dict(
        code=code,
        name="Rock Night",
        venue="Arena",
        category=Category.CONCERT,
        starts_at=starts_at,
        ticket_price=Decimal("49.99"),
    )
    return Event.create(EventDetails(**{**values, **overrides}))


def save(uow, event, seat_positions=()):
    with uow:
        uow.events.add(event)
        uow.seats.add_many([Seat.create(event.id, row, number) for row, number in seat_positions])
        uow.commit()


# --- events -----------------------------------------------------------------

def test_added_event_loads_by_id_and_code_with_all_fields(uow):
    event = make_event()
    save(uow, event)

    with uow:
        by_id = uow.events.get(event.id)
        by_code = uow.events.get_by_code("ROCK-27")

    for loaded in (by_id, by_code):
        assert loaded.details == event.details


def test_missing_event_returns_none(uow):
    with uow:
        assert uow.events.get(uuid4()) is None
        assert uow.events.get_by_code("NOPE") is None


def test_database_rejects_duplicate_code(uow):
    save(uow, make_event())

    with pytest.raises(DuplicateEventCodeError):
        save(uow, make_event())


def test_save_persists_changed_details(uow):
    event = make_event()
    save(uow, event)

    with uow:
        loaded = uow.events.get(event.id, for_update=True)
        loaded.update_details(make_event(code="JAZZ-27", name="Jazz").details)
        uow.events.save(loaded)
        uow.commit()

    with uow:
        assert uow.events.get(event.id).name == "Jazz"
        assert uow.events.get_by_code("JAZZ-27") is not None


def test_saving_to_a_taken_code_is_rejected(uow):
    save(uow, make_event(code="ROCK-27"))
    other = make_event(code="JAZZ-27")
    save(uow, other)

    with pytest.raises(DuplicateEventCodeError):
        with uow:
            loaded = uow.events.get(other.id)
            loaded.update_details(make_event(code="ROCK-27").details)
            uow.events.save(loaded)
            uow.commit()


def test_list_upcoming_returns_only_future_events_soonest_first(uow):
    later = make_event(code="LATER", starts_at=NOW + timedelta(days=60))
    sooner = make_event(code="SOONER", starts_at=NOW + timedelta(days=1))
    past = make_event(code="PAST", starts_at=NOW - timedelta(days=1))
    for event in (later, sooner, past):
        save(uow, event)

    with uow:
        upcoming = uow.events.list_upcoming(NOW)

    assert [e.code for e in upcoming] == ["SOONER", "LATER"]


# --- seats ------------------------------------------------------------------

def test_seats_list_in_row_then_number_order(uow):
    event = make_event()
    save(uow, event, [("AA", 1), ("B", 2), ("A", 10), ("A", 2), ("B", 1)])

    with uow:
        labels = [seat.label for seat in uow.seats.list_for_event(event.id)]

    assert labels == ["A2", "A10", "B1", "B2", "AA1"]


def test_new_seats_are_available(uow):
    event = make_event()
    save(uow, event, [("A", 1)])

    with uow:
        assert uow.seats.list_for_event(event.id)[0].status is SeatStatus.AVAILABLE


def test_count_available_per_event(uow):
    first, second, empty = make_event(code="ONE"), make_event(code="TWO"), make_event(code="NONE")
    save(uow, first, [("A", n) for n in range(1, 4)])
    save(uow, second, [("A", 1)])
    save(uow, empty)

    with uow:
        counts = uow.seats.count_available([first.id, second.id, empty.id])

    assert counts == {first.id: 3, second.id: 1, empty.id: 0}


def test_last_position_is_highest_row_and_number(uow):
    event = make_event()
    save(uow, event, [("A", 10), ("Z", 3), ("AA", 2), ("B", 1)])

    with uow:
        assert uow.seats.last_position(event.id) == ("AA", 2)


def test_last_position_of_event_without_seats_is_none(uow):
    event = make_event()
    save(uow, event)

    with uow:
        assert uow.seats.last_position(event.id) is None


def test_get_many_keeps_requested_order_and_skips_missing(uow):
    first, second = make_event(code="ONE"), make_event(code="TWO")
    save(uow, first)
    save(uow, second)

    with uow:
        loaded = uow.events.get_many([second.id, uuid4(), first.id])

    assert [e.code for e in loaded] == ["TWO", "ONE"]
