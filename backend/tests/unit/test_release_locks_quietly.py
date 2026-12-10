"""Lock release happens after the DB commit, so a Redis outage must not fail the request."""

import logging
from uuid import uuid4

from app.services.hold_releaser import release_locks_quietly
from tests.fakes import DownSeatLock


def test_redis_outage_on_release_is_logged_not_raised(caplog):
    with caplog.at_level(logging.WARNING):
        release_locks_quietly(DownSeatLock(), [uuid4()], owner="booking-1")

    assert "will expire on their own" in caplog.text
