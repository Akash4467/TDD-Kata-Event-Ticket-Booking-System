"""Search port: a read-optimized event index kept in step with Postgres (the source of truth)."""

from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from app.domain.errors import ValidationError
from app.domain.event import Category, Event


@dataclass(frozen=True)
class SearchCriteria:
    query: str | None = None
    category: Category | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    price_min: Decimal | None = None
    price_max: Decimal | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "query", (self.query or "").strip() or None)
        if self.price_min is not None and self.price_max is not None and self.price_min > self.price_max:
            raise ValidationError("Minimum price must not be above maximum price")
        if self.date_from is not None and self.date_to is not None and self.date_from > self.date_to:
            raise ValidationError("Start date must not be after end date")


class SearchIndex(ABC):
    @abstractmethod
    def upsert(self, event: Event) -> None:
        """Best effort: a failure is logged, not raised (Postgres already has the change)."""

    @abstractmethod
    def remove(self, event_id: UUID) -> None:
        """Best effort, like upsert."""

    @abstractmethod
    def search(self, criteria: SearchCriteria, now: datetime) -> list[UUID]:
        """Ids of matching events starting after `now`, best match first.
        Raises UnavailableError if the index can't be reached."""

    @abstractmethod
    def rebuild(self, events: Iterable[Event]) -> int:
        """Recreate the index from scratch with these events; returns how many were indexed."""
