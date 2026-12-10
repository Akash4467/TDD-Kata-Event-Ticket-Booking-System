"""Ticket count rule: a whole number, at least 1, at most the seats available."""

import pytest

from app.domain.booking import TicketCount
from app.domain.errors import ValidationError


def test_valid_count_is_kept():
    assert TicketCount(3, seats_available=5).value == 3


def test_count_equal_to_available_is_allowed():
    assert TicketCount(5, seats_available=5).value == 5


@pytest.mark.parametrize("value", [0, -1])
def test_count_below_one_is_rejected(value):
    with pytest.raises(ValidationError, match="at least 1"):
        TicketCount(value, seats_available=5)


@pytest.mark.parametrize("value", [1.5, "2", True, None])
def test_count_must_be_a_whole_number(value):
    with pytest.raises(ValidationError, match="whole number"):
        TicketCount(value, seats_available=5)


def test_count_above_available_is_rejected_with_numbers_in_message():
    with pytest.raises(ValidationError, match="6 tickets requested but only 5 seats are available"):
        TicketCount(6, seats_available=5)
