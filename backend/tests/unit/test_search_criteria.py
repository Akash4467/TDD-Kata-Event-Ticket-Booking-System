"""Search criteria validate their ranges and treat a blank query as no query."""

from datetime import UTC, datetime
from decimal import Decimal

import pytest

from app.domain.errors import ValidationError
from app.ports.search_index import SearchCriteria


def test_blank_query_means_no_text_search():
    assert SearchCriteria(query="   ").query is None
    assert SearchCriteria(query="  rock ").query == "rock"


def test_price_range_must_not_be_inverted():
    with pytest.raises(ValidationError, match="price"):
        SearchCriteria(price_min=Decimal("50"), price_max=Decimal("10"))


def test_date_range_must_not_be_inverted():
    with pytest.raises(ValidationError, match="date"):
        SearchCriteria(
            date_from=datetime(2027, 2, 1, tzinfo=UTC),
            date_to=datetime(2027, 1, 1, tzinfo=UTC),
        )


def test_equal_bounds_are_allowed():
    day = datetime(2027, 1, 1, tzinfo=UTC)

    SearchCriteria(price_min=Decimal("10"), price_max=Decimal("10"), date_from=day, date_to=day)
