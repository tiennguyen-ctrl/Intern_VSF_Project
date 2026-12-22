import asyncio
from datetime import timedelta

import pytest

from app.modules.ledger.models import BANK, REVENUE, TransferKind
from app.modules.ledger.repository import PostgresLedgerRepository
from app.modules.payment.errors import AmountMismatchError, InvalidOrderStateError
from app.modules.payment.models import OrderStatus
from app.modules.payment.provider import BankAccount, VietQrProvider
from app.modules.payment.repository import PostgresPaymentOrderRepository
from app.modules.payment.service import PaymentService
from tests.integration.conftest import requires_services

pytestmark = requires_services

PROVIDER = VietQrProvider(BankAccount("VCB", "0123456789", "EV DEMO"), "https://img.vietqr.io/image", "compact2")


def build_service(pool, lifetime=timedelta(hours=24)) -> PaymentService:
    return PaymentService(
        PostgresPaymentOrderRepository(pool), PostgresLedgerRepository(pool), PROVIDER, lifetime
    )


async def booked_amount(pool, order_id: int) -> int | None:
    return await pool.fetchval(
        "SELECT sum(e.amount_vnd) FROM ledger_entries e JOIN ledger_transfers t ON t.id = e.transfer_id "
        "WHERE t.idempotency_key = $1 AND e.account = $2", f"payment-order:{order_id}", REVENUE.name,
    )


def test_paying_an_order_marks_it_paid_and_books_the_money_from_bank_to_revenue(run_integration):
    async def scenario(env):
        service = build_service(env.pool)
        user_id = await env.add_user()
        order = await service.create_order(user_id, TransferKind.PENALTY, 20_000, f"{env.prefix}-reservation:1")
        paid = await service.mark_paid(order.reference, 20_000)
        assert paid.status is OrderStatus.PAID
        assert await booked_amount(env.pool, order.id) == 20_000
        bank = await env.pool.fetchval(
            "SELECT e.amount_vnd FROM ledger_entries e JOIN ledger_transfers t ON t.id = e.transfer_id "
            "WHERE t.idempotency_key = $1 AND e.account = $2", f"payment-order:{order.id}", BANK.name)
        assert bank == -20_000

    run_integration(scenario)


def test_the_same_bank_notice_arriving_many_times_at_once_books_the_money_once(run_integration):
    async def scenario(env):
        service = build_service(env.pool)
        user_id = await env.add_user()
        order = await service.create_order(user_id, TransferKind.CHARGE, 35_000, f"{env.prefix}-session:1")
        results = await asyncio.gather(*(service.mark_paid(order.reference, 35_000) for _ in range(8)))
        assert {r.status for r in results} == {OrderStatus.PAID}
        assert await booked_amount(env.pool, order.id) == 35_000  # 8 lần báo, chỉ một lần ghi sổ

    run_integration(scenario)


def test_wrong_amount_changes_nothing(run_integration):
    async def scenario(env):
        service = build_service(env.pool)
        user_id = await env.add_user()
        order = await service.create_order(user_id, TransferKind.PENALTY, 20_000, f"{env.prefix}-reservation:2")
        with pytest.raises(AmountMismatchError):
            await service.mark_paid(order.reference, 5_000)
        assert (await service.list_mine(user_id))[0].status is OrderStatus.PENDING
        assert await booked_amount(env.pool, order.id) is None

    run_integration(scenario)


def test_overdue_orders_expire_and_can_then_no_longer_be_paid(run_integration):
    async def scenario(env):
        service = build_service(env.pool, lifetime=timedelta(seconds=-1))  # hạn đã qua ngay khi tạo
        user_id = await env.add_user()
        penalty = await service.create_order(user_id, TransferKind.PENALTY, 20_000, f"{env.prefix}-reservation:3")
        order = await service.create_order(user_id, TransferKind.CHARGE, 35_000, f"{env.prefix}-session:3")
        assert await service.expire_overdue() >= 1  # có thể có đơn quá hạn của test khác dùng chung cơ sở dữ liệu
        assert await service.has_unpaid_penalty(user_id) is True  # đơn phạt quá hạn vẫn chưa bị chuyển 'expired'
        assert (await service.mark_paid(penalty.reference, 20_000)).status is OrderStatus.PAID
        with pytest.raises(InvalidOrderStateError):
            await service.mark_paid(order.reference, 20_000)
        with pytest.raises(InvalidOrderStateError):
            await service.instructions(user_id, order.id)

    run_integration(scenario)
