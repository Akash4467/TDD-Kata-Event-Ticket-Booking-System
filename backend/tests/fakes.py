"""In-memory test doubles for the ports, so services can be unit-tested without I/O."""

from datetime import datetime, timedelta
from uuid import UUID

from app.domain.errors import UnavailableError
from app.domain.event import Event
from app.domain.user import User
from app.ports.clock import Clock
from app.ports.repositories import UserRepository
from app.ports.search_index import SearchCriteria, SearchIndex
from app.ports.seat_lock import SeatLock
from app.ports.security import PasswordHasher
from app.ports.unit_of_work import UnitOfWork


class FixedClock(Clock):
    def __init__(self, now: datetime) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now

    def advance(self, delta: timedelta) -> None:
        self._now += delta


class FakePasswordHasher(PasswordHasher):
    def hash(self, raw: str) -> str:
        return f"hashed:{raw}"

    def verify(self, raw: str, hashed: str) -> bool:
        return hashed == f"hashed:{raw}"


class InMemoryUserRepository(UserRepository):
    def __init__(self) -> None:
        self._users: dict[UUID, User] = {}

    def add(self, user: User) -> None:
        self._users[user.id] = user

    def get(self, user_id: UUID) -> User | None:
        return self._users.get(user_id)

    def get_by_email(self, email: str) -> User | None:
        return next((u for u in self._users.values() if u.email == email), None)

    def remove(self, user_id: UUID) -> None:
        self._users.pop(user_id, None)


class FakeUnitOfWork(UnitOfWork):
    def __init__(self) -> None:
        self.users = InMemoryUserRepository()
        self.committed = False

    def commit(self) -> None:
        self.committed = True

    def rollback(self) -> None:
        pass


class FakeSearchIndex(SearchIndex):
    """Records writes; `search` returns whatever ids the test preloads in `results`."""

    def __init__(self) -> None:
        self.upserted: list[Event] = []
        self.removed: list[UUID] = []
        self.results: list[UUID] = []

    def upsert(self, event: Event) -> None:
        self.upserted.append(event)

    def remove(self, event_id: UUID) -> None:
        self.removed.append(event_id)

    def search(self, criteria: SearchCriteria, now: datetime) -> list[UUID]:
        return list(self.results)

    def rebuild(self, events) -> int:
        self.upserted = list(events)
        return len(self.upserted)


class GrantAllSeatLock(SeatLock):
    """A lock store that lost its keys: every lock succeeds, so only Postgres can stop double booking."""

    def acquire_all(self, seat_ids, owner, ttl) -> bool:
        return True

    def release_all(self, seat_ids, owner) -> None:
        pass


class DownSeatLock(SeatLock):
    """A lock store that can't be reached."""

    def acquire_all(self, seat_ids, owner, ttl) -> bool:
        raise UnavailableError("lock store down")

    def release_all(self, seat_ids, owner) -> None:
        raise UnavailableError("lock store down")
