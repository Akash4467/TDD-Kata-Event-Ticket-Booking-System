"""Auth endpoints end to end: HTTP → service → real Postgres."""

from fastapi import Depends

from app.api.dependencies import require_admin
from app.domain.user import User

CREDENTIALS = {"email": "alice@example.com", "password": "s3cret-pass"}


def _register(client, **overrides):
    return client.post("/api/auth/register", json={**CREDENTIALS, **overrides})


def _token(client, **overrides):
    body = {**CREDENTIALS, **overrides}
    return client.post("/api/auth/login", json=body).json()["access_token"]


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


# --- register ---------------------------------------------------------------

def test_register_creates_normal_user_without_exposing_password(client):
    response = _register(client)

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "alice@example.com"
    assert body["role"] == "user"
    assert "id" in body
    assert "password" not in body and "password_hash" not in body


def test_register_duplicate_email_is_409(client):
    _register(client)

    response = _register(client, email="ALICE@example.com")

    assert response.status_code == 409
    assert response.json() == {"detail": "Email is already registered"}


def test_register_invalid_email_is_422(client):
    assert _register(client, email="not-an-email").status_code == 422


def test_register_short_password_is_422(client):
    assert _register(client, password="short").status_code == 422


def test_register_ignores_role_in_body(client):
    response = client.post("/api/auth/register", json={**CREDENTIALS, "role": "admin"})

    assert response.json()["role"] == "user"


# --- login ------------------------------------------------------------------

def test_login_returns_bearer_token(client):
    _register(client)

    response = client.post("/api/auth/login", json=CREDENTIALS)

    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"]


def test_login_wrong_password_is_401(client):
    _register(client)

    response = client.post("/api/auth/login", json={**CREDENTIALS, "password": "wrong-pass"})

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid email or password"}


# --- current user -----------------------------------------------------------

def test_me_returns_logged_in_user(client):
    _register(client)

    response = client.get("/api/auth/me", headers=_auth(_token(client)))

    assert response.status_code == 200
    assert response.json()["email"] == "alice@example.com"


def test_me_without_token_is_401(client):
    response = client.get("/api/auth/me")

    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}


def test_me_with_invalid_token_is_401(client):
    assert client.get("/api/auth/me", headers=_auth("garbage")).status_code == 401


# --- admin guard ------------------------------------------------------------

def _mount_admin_route(client):
    @client.app.get("/api/test-admin-only")
    def admin_only(admin: User = Depends(require_admin)):
        return {"email": admin.email}


def test_admin_guard_rejects_normal_user_with_403(client):
    _mount_admin_route(client)
    _register(client)

    response = client.get("/api/test-admin-only", headers=_auth(_token(client)))

    assert response.status_code == 403
    assert response.json() == {"detail": "Admin access required"}


def test_admin_guard_allows_admin(client, container):
    _mount_admin_route(client)
    container.auth_service().create_admin("root@example.com", "s3cret-pass")

    token = _token(client, email="root@example.com")
    response = client.get("/api/test-admin-only", headers=_auth(token))

    assert response.status_code == 200
    assert response.json() == {"email": "root@example.com"}


def test_invalid_email_error_is_a_single_readable_message(client):
    response = client.post("/api/auth/register", json={"email": "not-an-email", "password": "s3cret-pass"})

    assert response.status_code == 422
    assert response.json()["detail"].startswith("email: ")
