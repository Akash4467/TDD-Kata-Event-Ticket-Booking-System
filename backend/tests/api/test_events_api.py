"""Event endpoints end to end: auth guards, validation, admin management, browsing."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

STARTS_AT = (datetime.now(UTC) + timedelta(days=30)).replace(microsecond=0)


def event_body(**overrides):
    body = {
        "code": "rock-27",
        "name": "Rock Night",
        "venue": "Arena",
        "category": "concert",
        "starts_at": STARTS_AT.isoformat(),
        "ticket_price": "49.99",
        "total_seats": 12,
    }
    return {**body, **overrides}


def create_event(client, admin_headers, **overrides):
    response = client.post("/api/events", json=event_body(**overrides), headers=admin_headers)
    assert response.status_code == 201, response.text
    return response.json()


# --- auth guards ------------------------------------------------------------

@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/events"),
        ("get", f"/api/events/{uuid4()}"),
        ("post", "/api/events"),
        ("put", f"/api/events/{uuid4()}"),
        ("post", f"/api/events/{uuid4()}/add-seats"),
    ],
)
def test_event_endpoints_require_login(client, method, path):
    assert client.request(method, path).status_code == 401


def test_normal_user_cannot_create_event(client, user_headers):
    response = client.post("/api/events", json=event_body(), headers=user_headers)

    assert response.status_code == 403


def test_normal_user_cannot_update_or_add_seats(client, admin_headers, user_headers):
    event_id = create_event(client, admin_headers)["id"]

    update = client.put(f"/api/events/{event_id}", json=event_body(), headers=user_headers)
    add = client.post(f"/api/events/{event_id}/add-seats", json={"seats": 5}, headers=user_headers)

    assert update.status_code == 403
    assert add.status_code == 403


# --- create -----------------------------------------------------------------

def test_admin_creates_event(client, admin_headers):
    body = create_event(client, admin_headers)

    assert body["code"] == "ROCK-27"
    assert body["name"] == "Rock Night"
    assert body["category"] == "concert"
    assert body["ticket_price"] == "49.99"
    assert body["seats_available"] == 12
    assert datetime.fromisoformat(body["starts_at"]) == STARTS_AT


def test_duplicate_code_is_409(client, admin_headers):
    create_event(client, admin_headers)

    response = client.post("/api/events", json=event_body(code="ROCK-27"), headers=admin_headers)

    assert response.status_code == 409
    assert response.json() == {"detail": "Event code 'ROCK-27' already exists"}


def test_event_in_the_past_is_422(client, admin_headers):
    past = (datetime.now(UTC) - timedelta(days=1)).isoformat()

    response = client.post("/api/events", json=event_body(starts_at=past), headers=admin_headers)

    assert response.status_code == 422
    assert response.json() == {"detail": "Event must start in the future"}


@pytest.mark.parametrize(
    "overrides",
    [
        {"ticket_price": "-1"},
        {"ticket_price": "10.999"},
        {"total_seats": 0},
        {"category": "opera"},
        {"starts_at": "2030-01-01T10:00:00"},  # no timezone
        {"name": ""},
    ],
)
def test_invalid_event_body_is_422(client, admin_headers, overrides):
    response = client.post("/api/events", json=event_body(**overrides), headers=admin_headers)

    assert response.status_code == 422


# --- browse -----------------------------------------------------------------

def test_user_lists_upcoming_events(client, admin_headers, user_headers):
    create_event(client, admin_headers, code="LATER", starts_at=(STARTS_AT + timedelta(days=5)).isoformat())
    create_event(client, admin_headers, code="SOONER")

    response = client.get("/api/events", headers=user_headers)

    assert response.status_code == 200
    assert [e["code"] for e in response.json()] == ["SOONER", "LATER"]


def test_user_gets_event_with_seat_map(client, admin_headers, user_headers):
    event_id = create_event(client, admin_headers, total_seats=3)["id"]

    response = client.get(f"/api/events/{event_id}", headers=user_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["seats_available"] == 3
    assert [(s["label"], s["status"]) for s in body["seats"]] == [
        ("A1", "available"),
        ("A2", "available"),
        ("A3", "available"),
    ]
    assert all("id" in seat for seat in body["seats"])


def test_missing_event_is_404(client, user_headers):
    response = client.get(f"/api/events/{uuid4()}", headers=user_headers)

    assert response.status_code == 404
    assert response.json() == {"detail": "Event not found"}


# --- update -----------------------------------------------------------------

def test_admin_updates_event(client, admin_headers):
    event_id = create_event(client, admin_headers)["id"]
    body = event_body(name="Rock Night II", ticket_price="60.00")
    body.pop("total_seats")

    response = client.put(f"/api/events/{event_id}", json=body, headers=admin_headers)

    assert response.status_code == 200
    assert response.json()["name"] == "Rock Night II"
    assert response.json()["ticket_price"] == "60.00"
    assert response.json()["seats_available"] == 12


def test_update_to_taken_code_is_409(client, admin_headers):
    create_event(client, admin_headers, code="ROCK-27")
    jazz_id = create_event(client, admin_headers, code="JAZZ-27")["id"]

    response = client.put(f"/api/events/{jazz_id}", json=event_body(code="ROCK-27"), headers=admin_headers)

    assert response.status_code == 409


def test_update_missing_event_is_404(client, admin_headers):
    response = client.put(f"/api/events/{uuid4()}", json=event_body(), headers=admin_headers)

    assert response.status_code == 404


# --- add seats --------------------------------------------------------------

def test_admin_adds_seats(client, admin_headers):
    event_id = create_event(client, admin_headers, total_seats=10)["id"]

    response = client.post(f"/api/events/{event_id}/add-seats", json={"seats": 50}, headers=admin_headers)

    assert response.status_code == 200
    assert response.json()["seats_available"] == 60


@pytest.mark.parametrize("seats", [0, -5, 1.5, "many"])
def test_add_seats_rejects_invalid_count(client, admin_headers, seats):
    event_id = create_event(client, admin_headers)["id"]

    response = client.post(f"/api/events/{event_id}/add-seats", json={"seats": seats}, headers=admin_headers)

    assert response.status_code == 422
