"""Pay, cancel and My Bookings end to end."""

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
    return client.post("/api/events", json=body, headers=admin_headers).json()


@pytest.fixture
def other_headers(client):
    client.post("/api/auth/register", json={"email": "bob@example.com", "password": "s3cret-pass"})
    token = client.post(
        "/api/auth/login", json={"email": "bob@example.com", "password": "s3cret-pass"}
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def hold(client, headers, event, tickets=2):
    response = client.post(f"/api/events/{event['id']}/book", json={"tickets": tickets}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def pay(client, headers, booking, outcome="success"):
    return client.post(f"/api/bookings/{booking['id']}/pay", json={"outcome": outcome}, headers=headers)


def seats_available(client, headers, event):
    return client.get(f"/api/events/{event['id']}", headers=headers).json()["seats_available"]


# --- pay ----------------------------------------------------------------------

def test_successful_payment_confirms_booking(client, user_headers, event):
    booking = hold(client, user_headers, event)

    response = pay(client, user_headers, booking)

    assert response.status_code == 200
    assert response.json()["status"] == "confirmed"
    assert seats_available(client, user_headers, event) == 3


def test_declined_payment_frees_seats(client, user_headers, event):
    booking = hold(client, user_headers, event)

    response = pay(client, user_headers, booking, outcome="declined")

    assert response.json()["status"] == "failed"
    assert seats_available(client, user_headers, event) == 5


def test_paying_twice_returns_same_result(client, user_headers, event):
    booking = hold(client, user_headers, event)
    pay(client, user_headers, booking)

    response = pay(client, user_headers, booking)

    assert response.status_code == 200
    assert response.json()["status"] == "confirmed"


def test_unknown_outcome_is_422(client, user_headers, event):
    booking = hold(client, user_headers, event)

    assert pay(client, user_headers, booking, outcome="maybe").status_code == 422


def test_paying_someone_elses_booking_is_403(client, user_headers, other_headers, event):
    booking = hold(client, user_headers, event)

    assert pay(client, other_headers, booking).status_code == 403


def test_paying_missing_booking_is_404(client, user_headers):
    assert pay(client, user_headers, {"id": str(uuid4())}).status_code == 404


# --- my bookings ----------------------------------------------------------------

def test_my_bookings_lists_only_mine(client, user_headers, other_headers, event):
    mine = hold(client, user_headers, event, tickets=1)
    hold(client, other_headers, event, tickets=1)

    response = client.get("/api/bookings/me", headers=user_headers)

    assert response.status_code == 200
    body = response.json()
    assert [b["id"] for b in body] == [mine["id"]]
    assert body[0]["event"]["name"] == "Rock Night"
    assert body[0]["total_price"] == "25.00"


def test_my_bookings_requires_login(client):
    assert client.get("/api/bookings/me").status_code == 401


# --- cancel -------------------------------------------------------------------

def test_cancel_returns_tickets(client, user_headers, event):
    booking = hold(client, user_headers, event)
    pay(client, user_headers, booking)

    response = client.post(f"/api/bookings/{booking['id']}/cancel", headers=user_headers)

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert seats_available(client, user_headers, event) == 5


def test_cancelling_twice_is_409(client, user_headers, event):
    booking = hold(client, user_headers, event)
    pay(client, user_headers, booking)
    client.post(f"/api/bookings/{booking['id']}/cancel", headers=user_headers)

    response = client.post(f"/api/bookings/{booking['id']}/cancel", headers=user_headers)

    assert response.status_code == 409
    assert response.json() == {"detail": "Booking is already cancelled"}


def test_only_owner_can_cancel(client, user_headers, other_headers, event):
    booking = hold(client, user_headers, event)
    pay(client, user_headers, booking)

    response = client.post(f"/api/bookings/{booking['id']}/cancel", headers=other_headers)

    assert response.status_code == 403
    assert seats_available(client, user_headers, event) == 3


def test_cancel_requires_login(client, user_headers, event):
    booking = hold(client, user_headers, event)

    assert client.post(f"/api/bookings/{booking['id']}/cancel").status_code == 401


# --- admin deletes the event ------------------------------------------------------

def test_admin_delete_cancels_bookings_which_stay_in_my_bookings(client, user_headers, admin_headers, event):
    booking = hold(client, user_headers, event)
    pay(client, user_headers, booking)

    response = client.delete(f"/api/events/{event['id']}", headers=admin_headers)

    assert response.status_code == 204
    assert client.get(f"/api/events/{event['id']}", headers=user_headers).status_code == 404
    assert client.get("/api/events", headers=user_headers).json() == []
    [kept] = client.get("/api/bookings/me", headers=user_headers).json()
    assert kept["status"] == "cancelled"
    assert kept["event_id"] is None
    assert kept["event"]["name"] == "Rock Night"
    assert kept["seats"] == booking["seats"]


def test_only_admin_can_delete_event(client, user_headers, event):
    assert client.delete(f"/api/events/{event['id']}", headers=user_headers).status_code == 403


def test_deleting_missing_event_is_404(client, admin_headers):
    assert client.delete(f"/api/events/{uuid4()}", headers=admin_headers).status_code == 404
