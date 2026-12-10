"""User entity: normalized email, role checks, new users get a fresh id."""

from app.domain.user import Role, User


def test_create_normalizes_email_and_defaults_to_user_role():
    user = User.create(email="  Alice@Example.COM ", password_hash="hashed")

    assert user.email == "alice@example.com"
    assert user.role is Role.USER
    assert user.password_hash == "hashed"
    assert not user.is_admin()


def test_admin_role():
    admin = User.create(email="root@example.com", password_hash="hashed", role=Role.ADMIN)

    assert admin.is_admin()


def test_each_new_user_gets_unique_id():
    first = User.create(email="a@example.com", password_hash="h")
    second = User.create(email="b@example.com", password_hash="h")

    assert first.id != second.id


def test_users_with_same_id_are_equal():
    user = User.create(email="a@example.com", password_hash="h")
    same = User(id=user.id, email="a@example.com", password_hash="h", role=Role.USER)

    assert user == same
