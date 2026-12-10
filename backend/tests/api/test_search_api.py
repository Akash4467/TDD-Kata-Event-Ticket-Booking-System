"""GET /api/events/search end to end, through real Elasticsearch and Postgres."""

from datetime import UTC, datetime, timedelta

import pytest

BASE = (datetime.now(UTC) + timedelta(days=10)).replace(microsecond=0)


def create_event(client, admin_headers, code, name, venue="Arena", category="concert", days=0, price="50.00"):
    body = {
        "code": code,
        "name": name,
        "venue": venue,
        "category": category,
        "starts_at": (BASE + timedelta(days=days)).isoformat(),
        "ticket_price": price,
        "total_seats": 5,
    }
    response = client.post("/api/events", json=body, headers=admin_headers)
    assert response.status_code == 201, response.text


@pytest.fixture
def catalogue(client, admin_headers):
    create_event(client, admin_headers, "ROCK", "Rock Night", days=0, price="50.00")
    create_event(client, admin_headers, "JAZZ", "Jazz Evening", venue="Blue Hall", days=5, price="30.00")
    create_event(client, admin_headers, "TECH", "PyCon India", venue="Expo Centre", category="conference", days=20, price="120.00")


def codes(response):
    assert response.status_code == 200, response.text
    return [event["code"] for event in response.json()]


def test_search_requires_login(client):
    assert client.get("/api/events/search", params={"q": "rock"}).status_code == 401


def test_search_by_text_with_typo(client, user_headers, catalogue):
    response = client.get("/api/events/search", params={"q": "jaz evning"}, headers=user_headers)

    assert codes(response) == ["JAZZ"]
    assert response.json()[0]["seats_available"] == 5


def test_search_by_category(client, user_headers, catalogue):
    response = client.get("/api/events/search", params={"category": "conference"}, headers=user_headers)

    assert codes(response) == ["TECH"]


def test_search_by_price_range(client, user_headers, catalogue):
    params = {"price_min": "40", "price_max": "100"}

    assert codes(client.get("/api/events/search", params=params, headers=user_headers)) == ["ROCK"]


def test_search_by_date_range(client, user_headers, catalogue):
    params = {
        "date_from": (BASE + timedelta(days=1)).isoformat(),
        "date_to": (BASE + timedelta(days=30)).isoformat(),
    }

    assert codes(client.get("/api/events/search", params=params, headers=user_headers)) == ["JAZZ", "TECH"]


def test_search_without_filters_lists_upcoming(client, user_headers, catalogue):
    assert codes(client.get("/api/events/search", headers=user_headers)) == ["ROCK", "JAZZ", "TECH"]


def test_updated_event_is_found_by_new_name(client, admin_headers, user_headers, catalogue):
    jazz = next(e for e in client.get("/api/events", headers=user_headers).json() if e["code"] == "JAZZ")
    body = {k: jazz[k] for k in ("code", "venue", "category", "starts_at", "ticket_price")}
    client.put(f"/api/events/{jazz['id']}", json={**body, "name": "Blues Evening"}, headers=admin_headers)

    assert codes(client.get("/api/events/search", params={"q": "blues"}, headers=user_headers)) == ["JAZZ"]


def test_inverted_price_range_is_422(client, user_headers):
    params = {"price_min": "100", "price_max": "10"}

    response = client.get("/api/events/search", params=params, headers=user_headers)

    assert response.status_code == 422
    assert response.json() == {"detail": "Minimum price must not be above maximum price"}


@pytest.mark.parametrize("params", [{"category": "opera"}, {"price_min": "-1"}, {"date_from": "2030-01-01T00:00:00"}])
def test_invalid_filters_are_422(client, user_headers, params):
    assert client.get("/api/events/search", params=params, headers=user_headers).status_code == 422
