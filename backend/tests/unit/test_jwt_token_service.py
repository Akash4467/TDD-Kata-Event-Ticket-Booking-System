"""JWT tokens: carry the user id and role, expire, and reject tampering."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.adapters.security.jwt_token_service import JwtTokenService
from app.domain.errors import AuthenticationError
from app.domain.user import Role, User
from tests.fakes import FixedClock

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)


def _service(clock=None, secret="test-secret-that-is-at-least-32-bytes"):
    return JwtTokenService(secret=secret, ttl=timedelta(minutes=60), clock=clock or FixedClock(NOW))


def _user():
    return User(id=uuid4(), email="a@example.com", password_hash="h", role=Role.ADMIN)


def test_issued_token_decodes_to_same_user_and_role():
    user = _user()
    service = _service()

    claims = service.decode(service.issue(user))

    assert claims.user_id == user.id
    assert claims.role is Role.ADMIN


def test_expired_token_is_rejected():
    token = _service(FixedClock(NOW)).issue(_user())
    later = _service(FixedClock(NOW + timedelta(minutes=61)))

    with pytest.raises(AuthenticationError):
        later.decode(token)


def test_token_signed_with_other_secret_is_rejected():
    token = _service(secret="other-secret-that-is-at-least-32-bytes").issue(_user())

    with pytest.raises(AuthenticationError):
        _service().decode(token)


def test_garbage_token_is_rejected():
    with pytest.raises(AuthenticationError):
        _service().decode("not-a-jwt")
