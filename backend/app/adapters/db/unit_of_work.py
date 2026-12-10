from sqlalchemy.orm import Session, sessionmaker

from app.adapters.db.booking_repository import SqlAlchemyBookingRepository
from app.adapters.db.event_repository import SqlAlchemyEventRepository
from app.adapters.db.seat_repository import SqlAlchemySeatRepository
from app.adapters.db.user_repository import SqlAlchemyUserRepository
from app.ports.unit_of_work import UnitOfWork


class SqlAlchemyUnitOfWork(UnitOfWork):
    """A fresh database session per `with` block; every repository shares it."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory
        self._session: Session | None = None

    @property
    def session(self) -> Session:
        if self._session is None:
            raise RuntimeError("Unit of work used outside a `with` block")
        return self._session

    def __enter__(self) -> "SqlAlchemyUnitOfWork":
        self._session = self._session_factory()
        self.users = SqlAlchemyUserRepository(self._session)
        self.events = SqlAlchemyEventRepository(self._session)
        self.seats = SqlAlchemySeatRepository(self._session)
        self.bookings = SqlAlchemyBookingRepository(self._session)
        return super().__enter__()

    def __exit__(self, *exc_info) -> None:
        try:
            super().__exit__(*exc_info)
        finally:
            self.session.close()
            self._session = None

    def commit(self) -> None:
        self.session.commit()

    def rollback(self) -> None:
        self.session.rollback()
