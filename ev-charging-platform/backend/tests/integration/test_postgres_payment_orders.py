import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from app.modules.ledger.models import TransferKind
from app.modules.payment.errors import InvalidOrderStateError, OrderNotFoundError, OrderSourceReusedError
from app.modules.payment.models import NewPaymentOrder, OrderStatus
from app.modules.payment.repository import PostgresPaymentOrderRepository
from tests.integration.conftest import requires_services

pytestmark = requires_services

NOW = datetime(2026, 12, 22, 8, tzinfo=UTC)


def new_order(user_id: int, source_key: str, amount: int = 10_000, expires_at=NOW + timedelta(hours=1)):
    return NewPaymentOrder(user_id, TransferKind.PENALTY, amount, source_key, expires_at)


def test_add_is_idempotent_per_source_key_and_rejects_a_different_order_on_the_same_key(run_integration):
    async def scenario(env):
        repo = PostgresPaymentOrderRepository(env.pool)
        user_id = await env.add_user()
        key = f"{env.prefix}-reservation:1"
        first = await repo.add(new_order(user_id, key))
        assert first.status is OrderStatus.PENDING and first.reference == f"EV{first.id}"
        assert await repo.add(new_order(user_id, key)) == first
        with pytest.raises(OrderSourceReusedError):
            await repo.add(new_order(user_id, key, amount=20_000))
        assert len(await repo.list_for_user(user_id)) == 1

    run_integration(scenario)


def test_admin_lookup_by_id_ignores_the_owner(run_integration):
    async def scenario(env):
        repo = PostgresPaymentOrderRepository(env.pool)
        order = await repo.add(new_order(await env.add_user(), f"{env.prefix}-reservation:9"))
        assert await repo.get_by_id(order.id) == order
        with pytest.raises(OrderNotFoundError):
            await repo.get_by_id(0)

    run_integration(scenario)


def test_orders_are_found_by_owner_and_by_reference(run_integration):
    async def scenario(env):
        repo = PostgresPaymentOrderRepository(env.pool)
        owner, stranger = await env.add_user(), await env.add_user("b")
        order = await repo.add(new_order(owner, f"{env.prefix}-reservation:2"))
        assert await repo.get(owner, order.id) == order
        assert await repo.get_by_reference(order.reference) == order
        with pytest.raises(OrderNotFoundError):
            await repo.get(stranger, order.id)
        with pytest.raises(OrderNotFoundError):
            await repo.get_by_reference("EV0")

    run_integration(scenario)


def test_status_changes_only_from_the_expected_state_so_two_payers_cannot_both_win(run_integration):
    async def scenario(env):
        repo = PostgresPaymentOrderRepository(env.pool)
        user_id = await env.add_user()
        order = await repo.add(new_order(user_id, f"{env.prefix}-session:3"))
        results = await asyncio.gather(
            *(repo.change_status(order.id, OrderStatus.PENDING, OrderStatus.PAID) for _ in range(5)),
            return_exceptions=True,
        )
        assert sum(isinstance(r, InvalidOrderStateError) for r in results) == 4
        assert (await repo.get(user_id, order.id)).status is OrderStatus.PAID

    run_integration(scenario)


def test_only_penalties_that_are_not_paid_count_as_debt(run_integration):
    async def scenario(env):
        repo = PostgresPaymentOrderRepository(env.pool)
        debtor, clean = await env.add_user(), await env.add_user("b")
        assert await repo.has_unpaid_penalty(debtor) is False
        charge = NewPaymentOrder(debtor, TransferKind.CHARGE, 5_000, f"{env.prefix}-session:1", NOW)
        await repo.add(charge)
        assert await repo.has_unpaid_penalty(debtor) is False  # phí sạc chưa trả không phải nợ phạt
        penalty = await repo.add(new_order(debtor, f"{env.prefix}-reservation:5"))
        assert await repo.has_unpaid_penalty(debtor) is True
        assert await repo.has_unpaid_penalty(clean) is False
        await repo.change_status(penalty.id, OrderStatus.PENDING, OrderStatus.EXPIRED)
        assert await repo.has_unpaid_penalty(debtor) is True
        await repo.change_status(penalty.id, OrderStatus.EXPIRED, OrderStatus.PAID)
        assert await repo.has_unpaid_penalty(debtor) is False

    run_integration(scenario)


def test_only_pending_orders_past_their_deadline_are_overdue(run_integration):
    async def scenario(env):
        repo = PostgresPaymentOrderRepository(env.pool)
        user_id = await env.add_user()
        late = await repo.add(new_order(user_id, f"{env.prefix}-a", expires_at=NOW - timedelta(minutes=1)))
        await repo.add(new_order(user_id, f"{env.prefix}-b", expires_at=NOW + timedelta(minutes=1)))
        paid = await repo.add(new_order(user_id, f"{env.prefix}-c", expires_at=NOW - timedelta(minutes=1)))
        await repo.change_status(paid.id, OrderStatus.PENDING, OrderStatus.PAID)
        assert [o.id for o in await repo.list_overdue(NOW, TransferKind.PENALTY)] == [late.id]
        assert await repo.list_overdue(NOW, TransferKind.CHARGE) == []  # chỉ lấy đúng loại được hỏi

    run_integration(scenario)
