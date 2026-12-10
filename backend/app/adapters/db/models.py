"""ORM records (persistence shape). Kept separate from domain entities; repositories map between them."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.adapters.db.database import Base
from app.domain.event import Category
from app.domain.seat import SeatStatus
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


class EventRecord(Base):
    __tablename__ = "events"
    __table_args__ = (
        UniqueConstraint("code", name="uq_events_code"),
        CheckConstraint("ticket_price >= 0", name="ck_events_ticket_price_non_negative"),
        Index("ix_events_starts_at", "starts_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(200))
    venue: Mapped[str] = mapped_column(String(200))
    category: Mapped[Category] = mapped_column(
        Enum(Category, name="event_category", values_callable=_enum_values)
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ticket_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class SeatRecord(Base):
    __tablename__ = "seats"
    __table_args__ = (
        UniqueConstraint("event_id", "row_label", "seat_number", name="uq_seats_position"),
        Index("ix_seats_event_status", "event_id", "status"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    event_id: Mapped[UUID] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    row_label: Mapped[str] = mapped_column(String(4))
    seat_number: Mapped[int]
    status: Mapped[SeatStatus] = mapped_column(
        Enum(SeatStatus, name="seat_status", values_callable=_enum_values),
        server_default=SeatStatus.AVAILABLE.value,
    )
