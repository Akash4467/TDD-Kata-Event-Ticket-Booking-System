"""Seat entity and the 10-per-row seat labeler."""

from uuid import uuid4

import pytest

from app.domain.errors import ValidationError
from app.domain.seat import Seat, SeatLabeler, SeatStatus


def test_new_seat_is_available_and_labelled_row_then_number():
    seat = Seat.create(event_id=uuid4(), row_label="B", seat_number=7)

    assert seat.label == "B7"
    assert seat.status is SeatStatus.AVAILABLE
    assert seat.is_available()


def _labels(positions):
    return [f"{row}{number}" for row, number in positions]


def test_first_seats_fill_row_a_then_b():
    positions = SeatLabeler().next_positions(last=None, count=12)

    assert _labels(positions) == [f"A{n}" for n in range(1, 11)] + ["B1", "B2"]


def test_continues_after_last_seat():
    positions = SeatLabeler().next_positions(last=("B", 8), count=4)

    assert _labels(positions) == ["B9", "B10", "C1", "C2"]


def test_rows_go_past_z_to_aa():
    positions = SeatLabeler().next_positions(last=("Z", 10), count=1)

    assert _labels(positions) == ["AA1"]


def test_row_after_az_is_ba():
    assert _labels(SeatLabeler().next_positions(last=("AZ", 10), count=1)) == ["BA1"]


@pytest.mark.parametrize("count", [0, -1])
def test_count_must_be_positive(count):
    with pytest.raises(ValidationError):
        SeatLabeler().next_positions(last=None, count=count)
