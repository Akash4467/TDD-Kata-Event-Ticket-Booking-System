"""Clock abstraction: services ask a Clock for 'now' so tests can control time."""

from datetime import UTC, datetime, timedelta

import pytest

from app.adapters.system_clock import SystemClock
from app.ports.clock import Clock


def test_clock_is_abstract():
    with pytest.raises(TypeError):
        Clock()


def test_system_clock_returns_current_utc_time():
    now = SystemClock().now()

    assert now.tzinfo is not None
    assert now.utcoffset() == timedelta(0)
    assert abs(datetime.now(UTC) - now) < timedelta(seconds=5)
