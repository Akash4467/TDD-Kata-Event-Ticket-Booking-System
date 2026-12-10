from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.adapters.db.models import UserRecord
from app.domain.errors import DuplicateEmailError
from app.domain.user import User
from app.ports.repositories import UserRepository


class SqlAlchemyUserRepository(UserRepository):
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, user: User) -> None:
        self._session.add(
            UserRecord(id=user.id, email=user.email, password_hash=user.password_hash, role=user.role)
        )
        try:
            self._session.flush()
        except IntegrityError as error:
            # The unique index is the real guard when two sign-ups race past the service check.
            if getattr(error.orig.diag, "constraint_name", None) == "uq_users_email":
                raise DuplicateEmailError() from error
            raise

    def get(self, user_id: UUID) -> User | None:
        return self._to_domain(self._session.get(UserRecord, user_id))

    def get_by_email(self, email: str) -> User | None:
        record = self._session.scalar(select(UserRecord).where(UserRecord.email == email))
        return self._to_domain(record)

    @staticmethod
    def _to_domain(record: UserRecord | None) -> User | None:
        if record is None:
            return None
        return User(id=record.id, email=record.email, password_hash=record.password_hash, role=record.role)
