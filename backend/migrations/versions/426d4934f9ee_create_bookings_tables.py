"""create bookings tables

Revision ID: 426d4934f9ee
Revises: 434c04194b1e
Create Date: 2026-12-11 00:32:18.026103

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '426d4934f9ee'
down_revision: Union[str, Sequence[str], None] = '434c04194b1e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


booking_status = sa.Enum("pending", "confirmed", "failed", "expired", "cancelled", name="booking_status")


def upgrade() -> None:
    op.create_table(
        "bookings",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("event_id", sa.Uuid(), sa.ForeignKey("events.id", ondelete="SET NULL"), nullable=True),
        sa.Column("event_code", sa.String(50), nullable=False),
        sa.Column("event_name", sa.String(200), nullable=False),
        sa.Column("event_venue", sa.String(200), nullable=False),
        sa.Column("event_starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("tickets", sa.Integer(), nullable=False),
        sa.Column("unit_price", sa.Numeric(10, 2), nullable=False),
        sa.Column("total_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("status", booking_status, nullable=False),
        sa.Column("booked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("hold_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("tickets >= 1", name="ck_bookings_tickets_positive"),
        sa.CheckConstraint("total_price = unit_price * tickets", name="ck_bookings_total_price"),
    )
    op.create_index("ix_bookings_user_booked_at", "bookings", ["user_id", "booked_at"])
    op.create_index("ix_bookings_event_status_hold", "bookings", ["event_id", "status", "hold_expires_at"])

    op.create_table(
        "booking_seats",
        sa.Column("booking_id", sa.Uuid(), sa.ForeignKey("bookings.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("seat_label", sa.String(10), primary_key=True),
        sa.Column("seat_id", sa.Uuid(), sa.ForeignKey("seats.id", ondelete="SET NULL"), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False),
    )

    op.add_column(
        "seats",
        sa.Column("booking_id", sa.Uuid(), sa.ForeignKey("bookings.id", ondelete="SET NULL"), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("seats", "booking_id")
    op.drop_table("booking_seats")
    op.drop_table("bookings")
    booking_status.drop(op.get_bind(), checkfirst=True)
