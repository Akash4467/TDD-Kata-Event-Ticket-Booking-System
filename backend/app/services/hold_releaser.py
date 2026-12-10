"""Lazily expires abandoned holds (the article's 'implicit status' cleanup, no cron needed).

Called at the start of reads and bookings for the events involved, so seat counts and seat maps
never show a hold whose 5 minutes are up.
"""

import logging
from collections.abc import Iterable
from uuid import UUID

from app.domain.errors import UnavailableError
from app.ports.clock import Clock
from app.ports.seat_lock import SeatLock
from app.ports.unit_of_work import UnitOfWork

logger = logging.getLogger(__name__)


class HoldReleaser:
    def __init__(self, uow: UnitOfWork, lock: SeatLock, clock: Clock) -> None:
        self._uow = uow
        self._lock = lock
        self._clock = clock

    def release_expired(self, event_ids: Iterable[UUID] | None = None) -> int:
        """Expire pending bookings past their deadline and free their seats. Returns how many."""
        with self._uow:
            expired = self._uow.bookings.list_expired_holds(
                self._clock.now(), None if event_ids is None else list(event_ids)
            )
            for booking in expired:
                booking.expire()
                self._uow.bookings.save(booking)
                self._uow.seats.release(booking.seat_ids, booking.id)
            self._uow.commit()
        for booking in expired:
            release_locks_quietly(self._lock, booking.seat_ids, str(booking.id))
        return len(expired)


def release_locks_quietly(lock: SeatLock, seat_ids: list[UUID], owner: str) -> None:
    """Release after the DB commit; if Redis is down the lock's TTL frees it anyway."""
    try:
        lock.release_all(seat_ids, owner)
    except UnavailableError:
        logger.warning("Could not release seat locks for %s; they will expire on their own", owner)
