"""SqlAlchemyUserRepository against real Postgres, reached through the Unit of Work."""

from uuid import uuid4

import pytest

from app.domain.errors import DuplicateEmailError
from app.domain.user import Role, User


def test_added_user_can_be_loaded_by_id_and_email(uow):
    user = User.create(email="alice@example.com", password_hash="hashed", role=Role.ADMIN)
    with uow:
        uow.users.add(user)
        uow.commit()

    with uow:
        by_id = uow.users.get(user.id)
        by_email = uow.users.get_by_email("alice@example.com")

    for loaded in (by_id, by_email):
        assert loaded == user
        assert loaded.email == "alice@example.com"
        assert loaded.password_hash == "hashed"
        assert loaded.role is Role.ADMIN


def test_missing_user_returns_none(uow):
    with uow:
        assert uow.users.get(uuid4()) is None
        assert uow.users.get_by_email("nobody@example.com") is None


def test_database_rejects_duplicate_email(uow):
    with uow:
        uow.users.add(User.create(email="alice@example.com", password_hash="h"))
        uow.commit()

    with pytest.raises(DuplicateEmailError):
        with uow:
            uow.users.add(User.create(email="alice@example.com", password_hash="h"))
            uow.commit()
