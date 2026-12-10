"""RedisSeatLock against real Redis: all-or-nothing holds with a TTL, released only by their owner."""

import time
from datetime import timedelta
from uuid import uuid4

import pytest
from redis import Redis
from redis.backoff import NoBackoff
from redis.retry import Retry

from app.adapters.redis.seat_lock import RedisSeatLock
from app.domain.errors import UnavailableError

HOLD = timedelta(minutes=5)


def key(seat_id):
    return f"lock:seat:{seat_id}"


def test_acquires_all_free_seats_with_owner_and_ttl(seat_lock, redis_client):
    seats = [uuid4(), uuid4()]

    assert seat_lock.acquire_all(seats, owner="booking-1", ttl=HOLD) is True

    for seat in seats:
        assert redis_client.get(key(seat)) == "booking-1"
        assert 0 < redis_client.pttl(key(seat)) <= HOLD.total_seconds() * 1000


def test_all_or_nothing_when_any_seat_is_taken(seat_lock, redis_client):
    taken, free = uuid4(), uuid4()
    seat_lock.acquire_all([taken], owner="booking-1", ttl=HOLD)

    assert seat_lock.acquire_all([free, taken], owner="booking-2", ttl=HOLD) is False

    assert redis_client.get(key(free)) is None  # not left half-locked
    assert redis_client.get(key(taken)) == "booking-1"


def test_release_only_removes_own_locks(seat_lock, redis_client):
    mine, theirs = uuid4(), uuid4()
    seat_lock.acquire_all([mine], owner="booking-1", ttl=HOLD)
    seat_lock.acquire_all([theirs], owner="booking-2", ttl=HOLD)

    seat_lock.release_all([mine, theirs], owner="booking-1")

    assert redis_client.get(key(mine)) is None
    assert redis_client.get(key(theirs)) == "booking-2"


def test_released_seat_can_be_locked_again(seat_lock):
    seat = uuid4()
    seat_lock.acquire_all([seat], owner="booking-1", ttl=HOLD)
    seat_lock.release_all([seat], owner="booking-1")

    assert seat_lock.acquire_all([seat], owner="booking-2", ttl=HOLD) is True


def test_lock_expires_after_ttl(seat_lock):
    seat = uuid4()
    seat_lock.acquire_all([seat], owner="booking-1", ttl=timedelta(milliseconds=200))

    time.sleep(0.3)

    assert seat_lock.acquire_all([seat], owner="booking-2", ttl=HOLD) is True


def test_unreachable_redis_raises_unavailable():
    client = Redis(host="127.0.0.1", port=1, socket_connect_timeout=1, retry=Retry(NoBackoff(), 0))
    lock = RedisSeatLock(client)

    with pytest.raises(UnavailableError):
        lock.acquire_all([uuid4()], owner="booking-1", ttl=HOLD)
    with pytest.raises(UnavailableError):
        lock.release_all([uuid4()], owner="booking-1")
    lock.release_all([], owner="booking-1")  # nothing to release: no call to Redis at all
