from collections.abc import Iterable
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.adapters.db.models import SeatRecord
from app.domain.seat import Position, Seat, SeatStatus
from app.ports.repositories import SeatRepository

# Seat-map order: shorter row labels first (Z before AA), then alphabetical, then number.
_SEAT_MAP_ORDER = (func.length(SeatRecord.row_label), SeatRecord.row_label, SeatRecord.seat_number)


class SqlAlchemySeatRepository(SeatRepository):
    def __init__(self, session: Session) -> None:
        self._session = session

    def add_many(self, seats: Iterable[Seat]) -> None:
        self._session.add_all(
            SeatRecord(
                id=seat.id,
                event_id=seat.event_id,
                row_label=seat.row_label,
                seat_number=seat.seat_number,
                status=seat.status,
            )
            for seat in seats
        )
        self._session.flush()

    def list_for_event(self, event_id: UUID) -> list[Seat]:
        records = self._session.scalars(
            select(SeatRecord).where(SeatRecord.event_id == event_id).order_by(*_SEAT_MAP_ORDER)
        )
        return [self._to_domain(record) for record in records]

    def count_available(self, event_ids: Iterable[UUID]) -> dict[UUID, int]:
        ids = list(event_ids)
        rows = self._session.execute(
            select(SeatRecord.event_id, func.count())
            .where(SeatRecord.event_id.in_(ids), SeatRecord.status == SeatStatus.AVAILABLE)
            .group_by(SeatRecord.event_id)
        )
        counts = dict.fromkeys(ids, 0)
        counts.update({event_id: count for event_id, count in rows})
        return counts

    def last_position(self, event_id: UUID) -> Position | None:
        row = self._session.execute(
            select(SeatRecord.row_label, SeatRecord.seat_number)
            .where(SeatRecord.event_id == event_id)
            .order_by(*(column.desc() for column in _SEAT_MAP_ORDER))
            .limit(1)
        ).first()
        return (row.row_label, row.seat_number) if row else None

    def get_many(self, seat_ids: Iterable[UUID]) -> list[Seat]:
        records = self._session.scalars(select(SeatRecord).where(SeatRecord.id.in_(list(seat_ids))))
        return [self._to_domain(record) for record in records]

    def pick_available(self, event_id: UUID, count: int) -> list[Seat]:
        records = self._session.scalars(
            select(SeatRecord)
            .where(SeatRecord.event_id == event_id, SeatRecord.status == SeatStatus.AVAILABLE)
            .order_by(*_SEAT_MAP_ORDER)
            .limit(count)
        )
        return [self._to_domain(record) for record in records]

    def mark_pending(self, seat_ids: Iterable[UUID], booking_id: UUID) -> int:
        # The `status = available` condition makes this a compare-and-set: Postgres locks each row
        # it updates, so of two concurrent bookings only one can flip a given seat.
        result = self._session.execute(
            update(SeatRecord)
            .where(SeatRecord.id.in_(list(seat_ids)), SeatRecord.status == SeatStatus.AVAILABLE)
            .values(status=SeatStatus.PENDING, booking_id=booking_id)
        )
        return result.rowcount

    def mark_booked(self, seat_ids: Iterable[UUID], booking_id: UUID) -> None:
        self._session.execute(
            update(SeatRecord)
            .where(SeatRecord.id.in_(list(seat_ids)), SeatRecord.booking_id == booking_id)
            .values(status=SeatStatus.BOOKED)
        )

    def release(self, seat_ids: Iterable[UUID], booking_id: UUID) -> None:
        self._session.execute(
            update(SeatRecord)
            .where(SeatRecord.id.in_(list(seat_ids)), SeatRecord.booking_id == booking_id)
            .values(status=SeatStatus.AVAILABLE, booking_id=None)
        )

    @staticmethod
    def _to_domain(record: SeatRecord) -> Seat:
        return Seat(record.id, record.event_id, record.row_label, record.seat_number, record.status)
