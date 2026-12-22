"""Test tích hợp với PostgreSQL và Redis thật.

Chỉ chạy khi có INTEGRATION_DATABASE_URL và INTEGRATION_REDIS_URL (CI đặt sẵn; máy cá nhân: `docker compose up -d`
rồi đặt hai biến này). Thiếu thì tự bỏ qua. Mỗi test dùng tiền tố riêng và dọn dữ liệu của chính nó.
"""
import asyncio
import os
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from uuid import uuid4

import asyncpg
import pytest
from redis.asyncio import Redis

from app.cache import create_redis
from app.db import SCHEMA

DATABASE_URL = os.getenv("INTEGRATION_DATABASE_URL")
REDIS_URL = os.getenv("INTEGRATION_REDIS_URL")

requires_services = pytest.mark.skipif(
    not (DATABASE_URL and REDIS_URL),
    reason="Cần INTEGRATION_DATABASE_URL và INTEGRATION_REDIS_URL (PostgreSQL và Redis thật)",
)


@dataclass(frozen=True)
class Env:
    pool: asyncpg.Pool
    redis: Redis
    prefix: str

    def charge_point_id(self, suffix: str = "1") -> str:
        return f"{self.prefix}-CP{suffix}"

    def email(self, suffix: str = "a") -> str:
        return f"{self.prefix}-{suffix}@example.com"

    async def add_user(self, suffix: str = "a") -> int:
        return await self.pool.fetchval(
            "INSERT INTO users (email, password_hash, full_name, role) VALUES ($1, 'h', 'Test', 'user') RETURNING id",
            self.email(suffix),
        )

    async def add_charge_point(self, suffix: str = "1", connectors: int = 1) -> str:
        charge_point_id = self.charge_point_id(suffix)
        await self.pool.execute("INSERT INTO charge_points (id, auth_key_hash) VALUES ($1, 'h')", charge_point_id)
        for number in range(1, connectors + 1):
            await self.pool.execute(
                "INSERT INTO connectors (charge_point_id, connector_id, status, error_code) "
                "VALUES ($1, $2, 'Available', 'NoError')",
                charge_point_id, number,
            )
        return charge_point_id


async def _cleanup(env: Env) -> None:
    like_cp, like_email = f"{env.prefix}-%", f"{env.prefix}-%@example.com"
    for table in ("reservations", "meter_values", "charging_sessions", "connectors"):
        await env.pool.execute(f"DELETE FROM {table} WHERE charge_point_id LIKE $1", like_cp)
    await env.pool.execute("DELETE FROM charge_points WHERE id LIKE $1", like_cp)
    # Sổ cái: khóa chống trùng của mỗi test luôn bắt đầu bằng tiền tố của test đó.
    await env.pool.execute(
        "DELETE FROM ledger_entries WHERE transfer_id IN "
        "(SELECT id FROM ledger_transfers WHERE idempotency_key LIKE $1)",
        f"{env.prefix}-%",
    )
    await env.pool.execute("DELETE FROM ledger_transfers WHERE idempotency_key LIKE $1", f"{env.prefix}-%")
    # Bút toán của đơn có khóa chống trùng 'payment-order:<id>' (không mang tiền tố test), xóa trước khi xóa đơn.
    test_orders = (
        "SELECT 'payment-order:' || id FROM payment_orders "
        "WHERE user_id IN (SELECT id FROM users WHERE email LIKE $1)"
    )
    await env.pool.execute(
        "DELETE FROM ledger_entries WHERE transfer_id IN "
        f"(SELECT id FROM ledger_transfers WHERE idempotency_key IN ({test_orders}))",
        like_email,
    )
    await env.pool.execute(f"DELETE FROM ledger_transfers WHERE idempotency_key IN ({test_orders})", like_email)
    await env.pool.execute(
        "DELETE FROM payment_orders WHERE user_id IN (SELECT id FROM users WHERE email LIKE $1)", like_email
    )
    await env.pool.execute(
        "DELETE FROM vehicles WHERE user_id IN (SELECT id FROM users WHERE email LIKE $1)", like_email
    )
    await env.pool.execute("DELETE FROM users WHERE email LIKE $1", like_email)
    async for key in env.redis.scan_iter(f"reservation:lock:{env.prefix}-*"):
        await env.redis.delete(key)


@pytest.fixture
def run_integration() -> Callable[[Callable[[Env], Awaitable]], object]:
    """Chạy một kịch bản async trên PostgreSQL và Redis thật rồi dọn dữ liệu (một event loop cho cả kịch bản)."""

    def run(scenario: Callable[[Env], Awaitable]):
        async def main():
            pool = await asyncpg.create_pool(DATABASE_URL)
            redis = await create_redis(REDIS_URL)
            env = Env(pool, redis, uuid4().hex[:8])
            try:
                await pool.execute(SCHEMA)
                return await scenario(env)
            finally:
                await _cleanup(env)
                await redis.aclose()
                await pool.close()

        return asyncio.run(main())

    return run
