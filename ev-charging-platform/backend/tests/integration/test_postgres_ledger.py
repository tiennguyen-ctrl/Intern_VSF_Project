import asyncio

import asyncpg
import pytest

from app.modules.ledger.errors import IdempotencyKeyReusedError
from app.modules.ledger.models import BANK, REVENUE, NewTransfer, TransferKind
from app.modules.ledger.repository import PostgresLedgerRepository
from tests.integration.conftest import requires_services

pytestmark = requires_services


def entry(env, key, amount=50_000, kind=TransferKind.CHARGE):
    return NewTransfer(kind, f"{env.prefix}-{key}", BANK, REVENUE, amount)


def test_transfer_writes_two_balanced_entries(run_integration):
    async def scenario(env):
        ledger = PostgresLedgerRepository(env.pool)

        done = await ledger.transfer(entry(env, "c1", 120_000))

        assert (done.kind, done.source, done.target, done.amount) == (TransferKind.CHARGE, BANK, REVENUE, 120_000)
        rows = await env.pool.fetch(
            "SELECT account, amount_vnd FROM ledger_entries WHERE transfer_id = $1 ORDER BY amount_vnd", done.id
        )
        assert [(r["account"], r["amount_vnd"]) for r in rows] == [(BANK.name, -120_000), (REVENUE.name, 120_000)]

    run_integration(scenario)


def test_same_idempotency_key_is_recorded_once(run_integration):
    async def scenario(env):
        ledger = PostgresLedgerRepository(env.pool)

        first = await ledger.transfer(entry(env, "c1"))
        again = await ledger.transfer(entry(env, "c1"))

        assert again == first
        count = await env.pool.fetchval(
            "SELECT count(*) FROM ledger_entries WHERE transfer_id = $1", first.id
        )
        assert count == 2

    run_integration(scenario)


def test_same_key_with_different_content_is_refused(run_integration):
    async def scenario(env):
        ledger = PostgresLedgerRepository(env.pool)
        await ledger.transfer(entry(env, "c1", 50_000))

        with pytest.raises(IdempotencyKeyReusedError):
            await ledger.transfer(entry(env, "c1", 99_000))
        with pytest.raises(IdempotencyKeyReusedError):
            await ledger.transfer(entry(env, "c1", 50_000, kind=TransferKind.PENALTY))

    run_integration(scenario)


def test_concurrent_requests_with_the_same_key_record_once(run_integration):
    async def scenario(env):
        ledger = PostgresLedgerRepository(env.pool)

        results = await asyncio.gather(*(ledger.transfer(entry(env, "c1")) for _ in range(8)))

        assert len({t.id for t in results}) == 1
        total = await env.pool.fetchval(
            "SELECT count(*) FROM ledger_transfers WHERE idempotency_key = $1", f"{env.prefix}-c1"
        )
        assert total == 1

    run_integration(scenario)


def test_database_rejects_an_unbalanced_ledger(run_integration):
    async def scenario(env):
        with pytest.raises(asyncpg.CheckViolationError, match="Sổ cái lệch"):
            async with env.pool.acquire() as connection, connection.transaction():
                transfer_id = await connection.fetchval(
                    "INSERT INTO ledger_transfers (kind, idempotency_key, amount_vnd) VALUES ('charge', $1, 100) "
                    "RETURNING id", f"{env.prefix}-bad",
                )
                await connection.execute(
                    "INSERT INTO ledger_entries (transfer_id, account, amount_vnd) VALUES ($1, 'system:bank', 100)",
                    transfer_id,
                )  # chỉ một dòng cộng, không có dòng trừ đối ứng

    run_integration(scenario)


def test_database_rejects_the_removed_topup_kind(run_integration):
    async def scenario(env):
        with pytest.raises(asyncpg.CheckViolationError):
            await env.pool.execute(
                "INSERT INTO ledger_transfers (kind, idempotency_key, amount_vnd) VALUES ('topup', $1, 100)",
                f"{env.prefix}-topup",
            )

    run_integration(scenario)


def test_wallets_table_no_longer_exists(run_integration):
    async def scenario(env):
        assert await env.pool.fetchval("SELECT to_regclass('public.wallets')") is None

    run_integration(scenario)
