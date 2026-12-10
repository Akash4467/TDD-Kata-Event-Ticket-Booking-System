"""AuthService use cases, tested with in-memory fakes (no database)."""

from datetime import UTC, datetime, timedelta

import pytest

from app.adapters.security.jwt_token_service import JwtTokenService
from app.domain.errors import AuthenticationError, DuplicateEmailError
from app.domain.user import Role
from app.services.auth_service import AuthService
from tests.fakes import FakePasswordHasher, FakeUnitOfWork, FixedClock

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)


@pytest.fixture
def uow():
    return FakeUnitOfWork()


@pytest.fixture
def tokens():
    return JwtTokenService(
        secret="test-secret-that-is-at-least-32-bytes", ttl=timedelta(hours=1), clock=FixedClock(NOW)
    )


@pytest.fixture
def service(uow, tokens):
    return AuthService(uow=uow, hasher=FakePasswordHasher(), tokens=tokens)


def test_register_stores_normal_user_with_hashed_password(service, uow):
    user = service.register("Alice@Example.com", "s3cret-pass")

    stored = uow.users.get_by_email("alice@example.com")
    assert stored == user
    assert stored.role is Role.USER
    assert stored.password_hash != "s3cret-pass"
    assert uow.committed


def test_register_rejects_duplicate_email_ignoring_case(service):
    service.register("alice@example.com", "s3cret-pass")

    with pytest.raises(DuplicateEmailError):
        service.register("ALICE@example.com", "another-pass")


def test_create_admin_stores_admin_user(service, uow):
    service.create_admin("root@example.com", "s3cret-pass")

    assert uow.users.get_by_email("root@example.com").is_admin()


def test_login_returns_token_for_that_user(service, tokens):
    user = service.register("alice@example.com", "s3cret-pass")

    token = service.login("Alice@example.com", "s3cret-pass")

    assert tokens.decode(token).user_id == user.id


@pytest.mark.parametrize(
    ("email", "password"),
    [("alice@example.com", "wrong-pass"), ("nobody@example.com", "s3cret-pass")],
)
def test_login_fails_with_same_message_for_wrong_password_or_unknown_email(service, email, password):
    service.register("alice@example.com", "s3cret-pass")

    with pytest.raises(AuthenticationError, match="Invalid email or password"):
        service.login(email, password)


def test_authenticate_returns_user_from_token(service):
    user = service.register("alice@example.com", "s3cret-pass")

    assert service.authenticate(service.login("alice@example.com", "s3cret-pass")) == user


def test_authenticate_rejects_token_of_deleted_user(service, uow):
    user = service.register("alice@example.com", "s3cret-pass")
    token = service.login("alice@example.com", "s3cret-pass")
    uow.users.remove(user.id)

    with pytest.raises(AuthenticationError):
        service.authenticate(token)


def test_authenticate_rejects_invalid_token(service):
    with pytest.raises(AuthenticationError):
        service.authenticate("garbage")
