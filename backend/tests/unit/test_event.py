"""Event entity and its details value object."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.domain.errors import ValidationError
from app.domain.event import Category, Event, EventDetails

START = datetime(2027, 3, 1, 19, 30, tzinfo=UTC)


def details(**overrides) -> EventDetails:
    values = dict(
        code="rock-27",
        name="Rock Night",
        venue="Arena",
        category=Category.CONCERT,
        starts_at=START,
        ticket_price=Decimal("49.99"),
    )
    return EventDetails(**{**values, **overrides})


def test_details_normalize_code_and_trim_text():
    d = details(code="  rock-27 ", name="  Rock Night ", venue=" Arena  ")

    assert d.code == "ROCK-27"
    assert d.name == "Rock Night"
    assert d.venue == "Arena"


@pytest.mark.parametrize("field", ["code", "name", "venue"])
def test_details_reject_blank_text(field):
    with pytest.raises(ValidationError):
        details(**{field: "   "})


def test_details_store_price_in_cents():
    assert str(details(ticket_price=Decimal("60")).ticket_price) == "60.00"


def test_details_reject_negative_price():
    with pytest.raises(ValidationError):
        details(ticket_price=Decimal("-0.01"))


def test_details_reject_time_without_timezone():
    with pytest.raises(ValidationError):
        details(starts_at=datetime(2027, 3, 1, 19, 30))


def test_create_gives_new_id_and_keeps_details():
    event = Event.create(details())

    assert event.id is not None
    assert event.code == "ROCK-27"
    assert event.category is Category.CONCERT
    assert event.ticket_price == Decimal("49.99")
    assert event.starts_at == START


def test_has_started_from_start_time_on():
    event = Event.create(details())

    assert not event.has_started(START - timedelta(seconds=1))
    assert event.has_started(START)
    assert event.has_started(START + timedelta(hours=1))


def test_update_details_replaces_all_fields_but_keeps_id():
    event = Event.create(details())
    original_id = event.id

    event.update_details(details(code="jazz-27", name="Jazz", category=Category.THEATRE))

    assert event.id == original_id
    assert event.code == "JAZZ-27"
    assert event.name == "Jazz"
    assert event.category is Category.THEATRE
