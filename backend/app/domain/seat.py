"""Seat entity (one row per seat per event) and the row/number labeler."""

from enum import StrEnum
from uuid import UUID, uuid4

from app.domain.errors import ValidationError


class SeatStatus(StrEnum):
    AVAILABLE = "available"
    PENDING = "pending"
    BOOKED = "booked"


class Seat:
    def __init__(self, id: UUID, event_id: UUID, row_label: str, seat_number: int, status: SeatStatus) -> None:
        self._id = id
        self._event_id = event_id
        self._row_label = row_label
        self._seat_number = seat_number
        self._status = status

    @classmethod
    def create(cls, event_id: UUID, row_label: str, seat_number: int) -> "Seat":
        return cls(uuid4(), event_id, row_label, seat_number, SeatStatus.AVAILABLE)

    @property
    def id(self) -> UUID:
        return self._id

    @property
    def event_id(self) -> UUID:
        return self._event_id

    @property
    def row_label(self) -> str:
        return self._row_label

    @property
    def seat_number(self) -> int:
        return self._seat_number

    @property
    def status(self) -> SeatStatus:
        return self._status

    @property
    def label(self) -> str:
        return f"{self._row_label}{self._seat_number}"

    def is_available(self) -> bool:
        return self._status is SeatStatus.AVAILABLE


Position = tuple[str, int]  # (row_label, seat_number)


class SeatLabeler:
    """Hands out seat positions in order: A1..A10, B1..B10, ..., Z10, AA1, ..."""

    def __init__(self, seats_per_row: int = 10) -> None:
        self._seats_per_row = seats_per_row

    def next_positions(self, last: Position | None, count: int) -> list[Position]:
        if count < 1:
            raise ValidationError("Number of seats must be at least 1")
        row, number = last if last else ("A", 0)
        positions = []
        for _ in range(count):
            if number == self._seats_per_row:
                row, number = self._next_row(row), 0
            number += 1
            positions.append((row, number))
        return positions

    @staticmethod
    def _next_row(row: str) -> str:
        # Row labels count like spreadsheet columns: A..Z, AA..AZ, BA, ...
        index = 0
        for char in row:
            index = index * 26 + (ord(char) - ord("A") + 1)
        index += 1
        label = ""
        while index:
            index, remainder = divmod(index - 1, 26)
            label = chr(ord("A") + remainder) + label
        return label
