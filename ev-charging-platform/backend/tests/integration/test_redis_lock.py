import asyncio
from datetime import UTC

import pytest

from app.modules.reservation.errors import SlotTakenError
from app.modules.reservation.locks import RedisSlotLock
from app.modules.reservation.models import NewReservation
from app.modules.reservation.repository import PostgresReservationRepository
from app.modules.reservation.service import ReservationService
from tests.integration.conftest import requires_services
from tests.policy import POLICY

pytestmark = requires_services


async def is_blocked(lock: RedisSlotLock, charge_point_id: str, connector_id: int) -> bool:
    try:
        async with lock.hold(charge_point_id, connector_id):
            return False
    except SlotTakenError:
        return True


def test_lock_blocks_the_same_connector_only_and_is_released(run_integration):
    async def scenario(env):
        lock, cp = RedisSlotLock(env.redis), env.charge_point_id()
        async with lock.hold(cp, 1):
            assert await is_blocked(lock, cp, 1)
            assert not await is_blocked(lock, cp, 2)
            assert not await is_blocked(lock, env.charge_point_id("2"), 1)
        assert not await is_blocked(lock, cp, 1)  # đã nhả sau khối
        with pytest.raises(RuntimeError):
            async with lock.hold(cp, 1):
                raise RuntimeError("lỗi giữa chừng")
        assert not await is_blocked(lock, cp, 1)  # nhả cả khi có lỗi

    run_integration(scenario)


def test_lock_expires_by_itself_and_old_owner_cannot_release_a_newer_lock(run_integration):
    async def scenario(env):
        cp = env.charge_point_id()
        short, long = RedisSlotLock(env.redis, ttl_ms=150), RedisSlotLock(env.redis, ttl_ms=5000)
        key = f"reservation:lock:{cp}:1"
        async with short.hold(cp, 1):
            await asyncio.sleep(0.3)
            assert await env.redis.get(key) is None  # tự hết hạn khi người giữ chưa nhả
            newer = long.hold(cp, 1)
            await newer.__aenter__()  # người mới giữ khóa
        assert await env.redis.get(key) is not None  # người cũ nhả xong mà khóa người mới còn nguyên
        await newer.__aexit__(None, None, None)
        assert await env.redis.get(key) is None

    run_integration(scenario)


def test_twenty_concurrent_reservations_for_one_connector_let_exactly_one_through(run_integration):
    async def scenario(env):
        cp = await env.add_charge_point()
        users = [await env.add_user(str(i)) for i in range(20)]
        service = ReservationService(PostgresReservationRepository(env.pool), RedisSlotLock(env.redis), POLICY)
        from datetime import datetime, timedelta

        start = datetime.now(UTC) + timedelta(hours=1)
        attempts = [service.reserve(NewReservation(u, cp, 1, start, start + timedelta(hours=1))) for u in users]
        results = await asyncio.gather(*attempts, return_exceptions=True)
        assert sum(not isinstance(r, Exception) for r in results) == 1
        assert sum(isinstance(r, SlotTakenError) for r in results) == 19
        held = await env.pool.fetchval(
            "SELECT count(*) FROM reservations WHERE charge_point_id = $1 AND status = 'held'", cp
        )
        assert held == 1

    run_integration(scenario)


def test_database_alone_still_prevents_double_booking_when_the_lock_is_bypassed(run_integration):
    async def scenario(env):
        from contextlib import asynccontextmanager
        from datetime import datetime, timedelta

        class NoLock:
            @asynccontextmanager
            async def hold(self, charge_point_id, connector_id):
                yield

        cp = await env.add_charge_point()
        users = [await env.add_user(str(i)) for i in range(10)]
        service = ReservationService(PostgresReservationRepository(env.pool), NoLock(), POLICY)
        start = datetime.now(UTC) + timedelta(hours=1)
        attempts = [service.reserve(NewReservation(u, cp, 1, start, start + timedelta(hours=1))) for u in users]
        results = await asyncio.gather(*attempts, return_exceptions=True)
        assert sum(not isinstance(r, Exception) for r in results) == 1
        assert all(isinstance(r, SlotTakenError) for r in results if isinstance(r, Exception))

    run_integration(scenario)
