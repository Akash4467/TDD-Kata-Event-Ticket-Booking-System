"""Ports for password hashing and access tokens."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from uuid import UUID

from app.domain.user import Role, User


class PasswordHasher(ABC):
    @abstractmethod
    def hash(self, raw: str) -> str: ...

    @abstractmethod
    def verify(self, raw: str, hashed: str) -> bool: ...


@dataclass(frozen=True)
class TokenClaims:
    user_id: UUID
    role: Role


class TokenService(ABC):
    @abstractmethod
    def issue(self, user: User) -> str: ...

    @abstractmethod
    def decode(self, token: str) -> TokenClaims:
        """Raises AuthenticationError if the token is invalid or expired."""
