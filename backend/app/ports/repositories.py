"""Repository ports: collection-like access to aggregates, with no persistence details."""

from abc import ABC, abstractmethod
from uuid import UUID

from app.domain.user import User


class UserRepository(ABC):
    @abstractmethod
    def add(self, user: User) -> None:
        """Raises DuplicateEmailError if the email is taken."""

    @abstractmethod
    def get(self, user_id: UUID) -> User | None: ...

    @abstractmethod
    def get_by_email(self, email: str) -> User | None:
        """`email` must already be normalized (see User.normalize_email)."""
