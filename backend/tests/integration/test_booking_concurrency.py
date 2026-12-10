"""Many users booking at the same moment never oversell: real threads, Postgres and Redis."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.domain.errors import SeatUnavailableError
from app.domain.event import Category, EventDetails
from app.domain.seat import SeatStatus

USERS = 10


@pytest.fixture
def event(container):
    details = EventDetails(
        code="HOT", name="Sold Out Show", venue="Arena", category=Category.CONCERT,
        starts_at=datetime.now(UTC) + timedelta(days=5), ticket_price=Decimal("99"),
    )
    return container.event_service().create(details, total_seats=5).event


@pytest.fixture
def users(container):
    auth = container.auth_service()
    return [auth.register(f"fan{i}@example.com", "s3cret-pass") for i in range(USERS)]


def race(container, users, **booking):
    """Every user tries to book at once; returns (successful bookings, number of seat conflicts)."""

    def attempt(user):
        try:
            return container.booking_service().book(user, **booking)
        except SeatUnavailableError:
            return None

    with ThreadPoolExecutor(max_workers=len(users)) as pool:
        results = list(pool.map(attempt, users))
    successes = [r for r in results if r is not None]
    return successes, len(results) - len(successes)


def test_only_one_user_gets_the_same_seat(container, event, users):
    seat_id = container.event_service().get(event.id).seats[0].id

    successes, conflicts = race(container, users, event_id=event.id, tickets=1, seat_ids=[seat_id])

    assert len(successes) == 1
    assert conflicts == USERS - 1
    assert container.event_service().get(event.id).seats_available == 4


def test_auto_picked_seats_are_never_double_booked(container, event, users):
    successes, _ = race(container, users, event_id=event.id, tickets=1)

    held_labels = [booking.seats[0].label for booking in successes]
    seats = container.event_service().get(event.id).seats
    assert 1 <= len(successes) <= 5
    assert len(held_labels) == len(set(held_labels))  # no seat in two bookings
    assert sum(seat.status is SeatStatus.PENDING for seat in seats) == len(successes)
