"""create events and seats tables

Revision ID: 434c04194b1e
Revises: 207f8fad1e60
Create Date: 2026-12-10 23:40:50.041515

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '434c04194b1e'
down_revision: Union[str, Sequence[str], None] = '207f8fad1e60'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


event_category = sa.Enum("concert", "conference", "sports", "theatre", name="event_category")
seat_status = sa.Enum("available", "pending", "booked", name="seat_status")


def upgrade() -> None:
    op.create_table(
        "events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("venue", sa.String(200), nullable=False),
        sa.Column("category", event_category, nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ticket_price", sa.Numeric(10, 2), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("code", name="uq_events_code"),
        sa.CheckConstraint("ticket_price >= 0", name="ck_events_ticket_price_non_negative"),
    )
    op.create_index("ix_events_starts_at", "events", ["starts_at"])

    op.create_table(
        "seats",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("event_id", sa.Uuid(), sa.ForeignKey("events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("row_label", sa.String(4), nullable=False),
        sa.Column("seat_number", sa.Integer(), nullable=False),
        sa.Column("status", seat_status, server_default="available", nullable=False),
        sa.UniqueConstraint("event_id", "row_label", "seat_number", name="uq_seats_position"),
    )
    op.create_index("ix_seats_event_status", "seats", ["event_id", "status"])


def downgrade() -> None:
    op.drop_table("seats")
    op.drop_table("events")
    seat_status.drop(op.get_bind(), checkfirst=True)
    event_category.drop(op.get_bind(), checkfirst=True)
