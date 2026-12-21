from collections.abc import AsyncGenerator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Protocol
from uuid import uuid4

from redis.asyncio import Redis

from app.modules.reservation.errors import SlotTakenError

DEFAULT_LOCK_TTL_MS = 5000

# Chỉ xóa khóa nếu giá trị vẫn là của mình, tránh xóa nhầm khóa của người khác khi khóa của mình đã hết hạn.
_RELEASE_SCRIPT = """
if redis.call('get', KEYS[1]) == ARGV[1] then
    return redis.call('del', KEYS[1])
end
return 0
"""


class SlotLock(Protocol):
    def hold(self, charge_point_id: str, connector_id: int) -> AbstractAsyncContextManager[None]:
        """Giữ khóa của một đầu sạc trong khối `async with`; ném SlotTakenError nếu đã có người giữ."""
        ...


class RedisSlotLock:
    def __init__(self, redis: Redis, ttl_ms: int = DEFAULT_LOCK_TTL_MS) -> None:
        self._redis = redis
        self._ttl_ms = ttl_ms

    @asynccontextmanager
    async def hold(self, charge_point_id: str, connector_id: int) -> AsyncGenerator[None, None]:
        key = f"reservation:lock:{charge_point_id}:{connector_id}"
        owner = uuid4().hex
        if not await self._redis.set(key, owner, nx=True, px=self._ttl_ms):
            raise SlotTakenError(connector_id)
        try:
            yield
        finally:
            await self._redis.eval(_RELEASE_SCRIPT, 1, key, owner)
