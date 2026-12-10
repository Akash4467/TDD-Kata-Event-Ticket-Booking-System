"""ORM records (persistence shape). Kept separate from domain entities; repositories map between them."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, Enum, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.adapters.db.database import Base
from app.domain.user import Role


def _enum_values(enum_cls) -> list[str]:
    return [member.value for member in enum_cls]


class UserRecord(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("email", name="uq_users_email"),)

    id: Mapped[UUID] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(Enum(Role, name="user_role", values_callable=_enum_values))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
