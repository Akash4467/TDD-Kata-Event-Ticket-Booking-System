from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.adapters.db.models import EventRecord
from app.domain.errors import DuplicateEventCodeError
from app.domain.event import Event, EventDetails
from app.ports.repositories import EventRepository


class SqlAlchemyEventRepository(EventRepository):
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, event: Event) -> None:
        record = EventRecord(id=event.id)
        self._copy_details(event, record)
        self._session.add(record)
        self._flush(event.code)

    def get(self, event_id: UUID, for_update: bool = False) -> Event | None:
        query = select(EventRecord).where(EventRecord.id == event_id)
        if for_update:
            query = query.with_for_update()
        return self._to_domain(self._session.scalar(query))

    def get_by_code(self, code: str) -> Event | None:
        return self._to_domain(self._session.scalar(select(EventRecord).where(EventRecord.code == code)))

    def get_many(self, event_ids: list[UUID]) -> list[Event]:
        records = self._session.scalars(select(EventRecord).where(EventRecord.id.in_(event_ids)))
        by_id = {record.id: record for record in records}
        return [self._to_domain(by_id[event_id]) for event_id in event_ids if event_id in by_id]

    def save(self, event: Event) -> None:
        record = self._session.get(EventRecord, event.id)
        self._copy_details(event, record)
        self._flush(event.code)

    def delete(self, event_id: UUID) -> None:
        # Seats go via ON DELETE CASCADE; bookings.event_id and booking_seats.seat_id via SET NULL.
        self._session.execute(delete(EventRecord).where(EventRecord.id == event_id))

    def list_all(self) -> list[Event]:
        return [self._to_domain(record) for record in self._session.scalars(select(EventRecord))]

    def list_upcoming(self, now: datetime) -> list[Event]:
        records = self._session.scalars(
            select(EventRecord).where(EventRecord.starts_at > now).order_by(EventRecord.starts_at)
        )
        return [self._to_domain(record) for record in records]

    def _flush(self, code: str) -> None:
        try:
            self._session.flush()
        except IntegrityError as error:
            # The unique index is the real guard when two admins race past the service check.
            if getattr(error.orig.diag, "constraint_name", None) == "uq_events_code":
                raise DuplicateEventCodeError(code) from error
            raise

    @staticmethod
    def _copy_details(event: Event, record: EventRecord) -> None:
        details = event.details
        record.code = details.code
        record.name = details.name
        record.venue = details.venue
        record.category = details.category
        record.starts_at = details.starts_at
        record.ticket_price = details.ticket_price

    @staticmethod
    def _to_domain(record: EventRecord | None) -> Event | None:
        if record is None:
            return None
        return Event(
            id=record.id,
            details=EventDetails(
                code=record.code,
                name=record.name,
                venue=record.venue,
                category=record.category,
                starts_at=record.starts_at,
                ticket_price=record.ticket_price,
            ),
        )
