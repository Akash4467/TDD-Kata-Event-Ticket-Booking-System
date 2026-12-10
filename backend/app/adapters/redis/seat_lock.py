"""Redis seat locks. Lua scripts run atomically inside Redis, so a multi-seat hold is all-or-nothing
and a release can never delete a lock another booking took over after ours expired."""

from collections.abc import Sequence
from datetime import timedelta
from uuid import UUID

from redis import Redis
from redis.exceptions import RedisError

from app.domain.errors import UnavailableError
from app.ports.seat_lock import SeatLock

# KEYS = seat lock keys, ARGV[1] = owner, ARGV[2] = ttl in ms. Returns 1 if all locked, else 0.
_ACQUIRE_ALL = """
for i, key in ipairs(KEYS) do
  if not redis.call('SET', key, ARGV[1], 'NX', 'PX', ARGV[2]) then
    for j = 1, i - 1 do redis.call('DEL', KEYS[j]) end
    return 0
  end
end
return 1
"""

# Compare-and-delete: only remove locks whose value is still our owner token.
_RELEASE_ALL = """
for _, key in ipairs(KEYS) do
  if redis.call('GET', key) == ARGV[1] then redis.call('DEL', key) end
end
return 1
"""


class RedisSeatLock(SeatLock):
    def __init__(self, client: Redis) -> None:
        self._acquire = client.register_script(_ACQUIRE_ALL)
        self._release = client.register_script(_RELEASE_ALL)

    def acquire_all(self, seat_ids: Sequence[UUID], owner: str, ttl: timedelta) -> bool:
        try:
            locked = self._acquire(keys=self._keys(seat_ids), args=[owner, int(ttl.total_seconds() * 1000)])
        except RedisError as error:
            raise UnavailableError("Booking is temporarily unavailable, please try again") from error
        return locked == 1

    def release_all(self, seat_ids: Sequence[UUID], owner: str) -> None:
        if not seat_ids:
            return
        try:
            self._release(keys=self._keys(seat_ids), args=[owner])
        except RedisError as error:
            raise UnavailableError("Could not release seat locks") from error

    @staticmethod
    def _keys(seat_ids: Sequence[UUID]) -> list[str]:
        return [f"lock:seat:{seat_id}" for seat_id in seat_ids]
