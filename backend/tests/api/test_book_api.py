"""POST /api/events/{id}/book end to end."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

STARTS_AT = (datetime.now(UTC) + timedelta(days=30)).replace(microsecond=0)


@pytest.fixture
def event(client, admin_headers):
    body = {
        "code": "ROCK", "name": "Rock Night", "venue": "Arena", "category": "concert",
        "starts_at": STARTS_AT.isoformat(), "ticket_price": "25.00", "total_seats": 5,
    }
    response = client.post("/api/events", json=body, headers=admin_headers)
    assert response.status_code == 201
    return response.json()


def seats(client, headers, event):
    return {s["label"]: s for s in client.get(f"/api/events/{event['id']}", headers=headers).json()["seats"]}


def book(client, headers, event, **body):
    return client.post(f"/api/events/{event['id']}/book", json=body, headers=headers)


def test_booking_requires_login(client, event):
    assert client.post(f"/api/events/{event['id']}/book", json={"tickets": 1}).status_code == 401


def test_booking_chosen_seats_returns_pending_booking(client, user_headers, event):
    chosen = seats(client, user_headers, event)
    seat_ids = [chosen["A2"]["id"], chosen["A3"]["id"]]

    response = book(client, user_headers, event, tickets=2, seat_ids=seat_ids)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "pending"
    assert body["tickets"] == 2
    assert body["seats"] == ["A2", "A3"]
    assert body["unit_price"] == "25.00"
    assert body["total_price"] == "50.00"
    assert body["event"]["code"] == "ROCK"
    assert body["event_id"] == event["id"]
    hold_minutes = (
        datetime.fromisoformat(body["hold_expires_at"]) - datetime.fromisoformat(body["booked_at"])
    ).total_seconds() / 60
    assert hold_minutes == 5


def test_booking_decreases_seats_available_and_marks_seats_pending(client, user_headers, event):
    book(client, user_headers, event, tickets=2)

    detail = client.get(f"/api/events/{event['id']}", headers=user_headers).json()

    assert detail["seats_available"] == 3
    assert [s["status"] for s in detail["seats"][:3]] == ["pending", "pending", "available"]


@pytest.mark.parametrize(
    ("tickets", "message"),
    [
        (0, "Number of tickets must be at least 1"),
        (-2, "Number of tickets must be at least 1"),
        (6, "6 tickets requested but only 5 seats are available"),
    ],
)
def test_invalid_ticket_count_is_422_with_clear_message(client, user_headers, event, tickets, message):
    response = book(client, user_headers, event, tickets=tickets)

    assert response.status_code == 422
    assert response.json() == {"detail": message}
    assert client.get(f"/api/events/{event['id']}", headers=user_headers).json()["seats_available"] == 5


@pytest.mark.parametrize("tickets", [1.5, "two", None])
def test_non_integer_ticket_count_is_422_with_readable_message(client, user_headers, event, tickets):
    response = book(client, user_headers, event, tickets=tickets)

    assert response.status_code == 422
    assert response.json() == {"detail": "tickets: Input should be a valid integer"}


def test_seat_ids_must_match_ticket_count(client, user_headers, event):
    seat_id = seats(client, user_headers, event)["A1"]["id"]

    response = book(client, user_headers, event, tickets=2, seat_ids=[seat_id])

    assert response.status_code == 422


def test_already_held_seat_is_409(client, user_headers, event):
    seat_id = seats(client, user_headers, event)["A1"]["id"]
    book(client, user_headers, event, tickets=1, seat_ids=[seat_id])

    response = book(client, user_headers, event, tickets=1, seat_ids=[seat_id])

    assert response.status_code == 409
    assert response.json() == {"detail": "One or more selected seats are no longer available"}


def test_missing_event_is_404(client, user_headers):
    response = client.post(f"/api/events/{uuid4()}/book", json={"tickets": 1}, headers=user_headers)

    assert response.status_code == 404


def test_missing_body_field_names_the_field(client, user_headers, event):
    response = client.post(f"/api/events/{event['id']}/book", json={}, headers=user_headers)

    assert response.status_code == 422
    assert response.json() == {"detail": "tickets: Field required"}
