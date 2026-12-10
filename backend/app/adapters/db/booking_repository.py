from collections.abc import Iterable
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.db.models import BookingRecord, BookingSeatRecord
from app.domain.booking import BookedSeat, Booking, BookingStatus, EventSnapshot
from app.ports.repositories import BookingRepository


class SqlAlchemyBookingRepository(BookingRepository):
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, booking: Booking) -> None:
        self._session.add(
            BookingRecord(
                id=booking.id,
                user_id=booking.user_id,
                event_id=booking.event_id,
                event_code=booking.event.code,
                event_name=booking.event.name,
                event_venue=booking.event.venue,
                event_starts_at=booking.event.starts_at,
                tickets=booking.tickets,
                unit_price=booking.unit_price,
                total_price=booking.total_price,
                status=booking.status,
                booked_at=booking.booked_at,
                hold_expires_at=booking.hold_expires_at,
            )
        )
        self._session.add_all(
            BookingSeatRecord(booking_id=booking.id, seat_label=seat.label, seat_id=seat.seat_id, position=i)
            for i, seat in enumerate(booking.seats)
        )
        self._session.flush()

    def get(self, booking_id: UUID, for_update: bool = False) -> Booking | None:
        query = select(BookingRecord).where(BookingRecord.id == booking_id)
        if for_update:
            query = query.with_for_update()
        record = self._session.scalar(query)
        return self._to_domain([record])[0] if record else None

    def save(self, booking: Booking) -> None:
        self._session.get(BookingRecord, booking.id).status = booking.status
        self._session.flush()

    def list_active_for_event(self, event_id: UUID) -> list[Booking]:
        query = (
            select(BookingRecord)
            .where(
                BookingRecord.event_id == event_id,
                BookingRecord.status.in_([BookingStatus.PENDING, BookingStatus.CONFIRMED]),
            )
            .with_for_update()
        )
        return self._to_domain(list(self._session.scalars(query)))

    def list_for_user(self, user_id: UUID) -> list[Booking]:
        query = (
            select(BookingRecord)
            .where(BookingRecord.user_id == user_id)
            .order_by(BookingRecord.booked_at.desc())
        )
        return self._to_domain(list(self._session.scalars(query)))

    def list_expired_holds(self, now: datetime, event_ids: Iterable[UUID] | None = None) -> list[Booking]:
        query = (
            select(BookingRecord)
            .where(BookingRecord.status == BookingStatus.PENDING, BookingRecord.hold_expires_at <= now)
            .order_by(BookingRecord.booked_at)
            .with_for_update(skip_locked=True)
        )
        if event_ids is not None:
            query = query.where(BookingRecord.event_id.in_(list(event_ids)))
        return self._to_domain(list(self._session.scalars(query)))

    def _to_domain(self, records: list[BookingRecord]) -> list[Booking]:
        seats_by_booking: dict[UUID, list[BookedSeat]] = {record.id: [] for record in records}
        if records:
            seat_rows = self._session.scalars(
                select(BookingSeatRecord)
                .where(BookingSeatRecord.booking_id.in_(list(seats_by_booking)))
                .order_by(BookingSeatRecord.booking_id, BookingSeatRecord.position)
            )
            for row in seat_rows:
                seats_by_booking[row.booking_id].append(BookedSeat(row.seat_id, row.seat_label))
        return [
            Booking(
                id=record.id,
                user_id=record.user_id,
                event_id=record.event_id,
                event=EventSnapshot(
                    code=record.event_code,
                    name=record.event_name,
                    venue=record.event_venue,
                    starts_at=record.event_starts_at,
                ),
                seats=seats_by_booking[record.id],
                unit_price=record.unit_price,
                status=record.status,
                booked_at=record.booked_at,
                hold_expires_at=record.hold_expires_at,
            )
            for record in records
        ]
