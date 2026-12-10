"""Request/response shapes for the auth endpoints."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.domain.user import Role, User


class Credentials(BaseModel):
    email: EmailStr
    # 72 is bcrypt's input limit; the hasher also checks bytes for multi-byte characters.
    password: str = Field(min_length=8, max_length=72)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: UUID
    email: str
    role: Role

    @classmethod
    def from_domain(cls, user: User) -> "UserResponse":
        return cls(id=user.id, email=user.email, role=user.role)


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
