"""User entity and role."""

from enum import StrEnum
from uuid import UUID, uuid4


class Role(StrEnum):
    USER = "user"
    ADMIN = "admin"


class User:
    def __init__(self, id: UUID, email: str, password_hash: str, role: Role) -> None:
        self._id = id
        self._email = email
        self._password_hash = password_hash
        self._role = role

    @classmethod
    def create(cls, email: str, password_hash: str, role: Role = Role.USER) -> "User":
        return cls(id=uuid4(), email=cls.normalize_email(email), password_hash=password_hash, role=role)

    @staticmethod
    def normalize_email(email: str) -> str:
        return email.strip().lower()

    @property
    def id(self) -> UUID:
        return self._id

    @property
    def email(self) -> str:
        return self._email

    @property
    def password_hash(self) -> str:
        return self._password_hash

    @property
    def role(self) -> Role:
        return self._role

    def is_admin(self) -> bool:
        return self._role is Role.ADMIN

    def __eq__(self, other: object) -> bool:
        return isinstance(other, User) and other.id == self.id

    def __hash__(self) -> int:
        return hash(self._id)
