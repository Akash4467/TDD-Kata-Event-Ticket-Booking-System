from abc import ABC, abstractmethod
from collections.abc import Sequence
from datetime import timedelta
from uuid import UUID


class SeatLock(ABC):
    """Short-lived, self-expiring holds on seats (the article's distributed lock with TTL)."""

    @abstractmethod
    def acquire_all(self, seat_ids: Sequence[UUID], owner: str, ttl: timedelta) -> bool:
        """Lock every seat for `owner`, or none of them. False if any seat is already locked.
        Raises UnavailableError if the lock store can't be reached."""

    @abstractmethod
    def release_all(self, seat_ids: Sequence[UUID], owner: str) -> None:
        """Release the seats this owner holds; locks held by others are left alone."""
