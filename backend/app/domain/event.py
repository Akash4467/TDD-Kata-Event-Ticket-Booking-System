"""Event entity and the details an admin can set on it."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID, uuid4

from app.domain.errors import ValidationError

_CENTS = Decimal("0.01")


class Category(StrEnum):
    CONCERT = "concert"
    CONFERENCE = "conference"
    SPORTS = "sports"
    THEATRE = "theatre"


@dataclass(frozen=True)
class EventDetails:
    """Everything about an event except its id and seats. Normalized and validated on creation."""

    code: str
    name: str
    venue: str
    category: Category
    starts_at: datetime
    ticket_price: Decimal

    def __post_init__(self) -> None:
        # Frozen dataclass: normalize via object.__setattr__ once, at construction.
        object.__setattr__(self, "code", self.code.strip().upper())
        object.__setattr__(self, "name", self.name.strip())
        object.__setattr__(self, "venue", self.venue.strip())
        for field in ("code", "name", "venue"):
            if not getattr(self, field):
                raise ValidationError(f"Event {field} must not be blank")
        if not self.ticket_price.is_finite() or self.ticket_price < 0:
            raise ValidationError("Ticket price must not be negative")
        object.__setattr__(self, "ticket_price", self.ticket_price.quantize(_CENTS))
        if self.starts_at.tzinfo is None:
            raise ValidationError("Event start time must include a timezone")


class Event:
    def __init__(self, id: UUID, details: EventDetails) -> None:
        self._id = id
        self._details = details

    @classmethod
    def create(cls, details: EventDetails) -> "Event":
        return cls(id=uuid4(), details=details)

    @property
    def id(self) -> UUID:
        return self._id

    @property
    def details(self) -> EventDetails:
        return self._details

    @property
    def code(self) -> str:
        return self._details.code

    @property
    def name(self) -> str:
        return self._details.name

    @property
    def venue(self) -> str:
        return self._details.venue

    @property
    def category(self) -> Category:
        return self._details.category

    @property
    def starts_at(self) -> datetime:
        return self._details.starts_at

    @property
    def ticket_price(self) -> Decimal:
        return self._details.ticket_price

    def has_started(self, now: datetime) -> bool:
        return now >= self.starts_at

    def update_details(self, details: EventDetails) -> None:
        self._details = details

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Event) and other.id == self.id

    def __hash__(self) -> int:
        return hash(self._id)
