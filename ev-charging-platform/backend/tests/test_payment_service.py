import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from app.modules.ledger.models import BANK, REVENUE, TransferKind
from app.modules.payment.errors import (
    AmountMismatchError,
    InvalidOrderStateError,
    OrderNotFoundError,
    OrderSourceReusedError,
)
from app.modules.payment.models import OrderStatus
from app.modules.payment.provider import BankAccount, VietQrProvider
from app.modules.payment.service import PaymentService
from tests.fakes import InMemoryLedgerRepository, InMemoryPaymentOrderRepository
from tests.reservation_service.support import MovableClock

NOW = datetime(2026, 12, 22, 8, tzinfo=UTC)
LIFETIME = timedelta(hours=24)


@pytest.fixture
def orders() -> InMemoryPaymentOrderRepository:
    return InMemoryPaymentOrderRepository()


@pytest.fixture
def ledger() -> InMemoryLedgerRepository:
    return InMemoryLedgerRepository()


@pytest.fixture
def clock() -> MovableClock:
    return MovableClock(NOW)


@pytest.fixture
def service(orders, ledger, clock) -> PaymentService:
    provider = VietQrProvider(BankAccount("VCB", "0123456789", "EV DEMO"), "https://img.vietqr.io/image", "compact2")
    return PaymentService(orders, ledger, provider, LIFETIME, clock=clock)


def create(service, source_key="reservation:1", amount=20_000, user_id=1, kind=TransferKind.PENALTY):
    return asyncio.run(service.create_order(user_id, kind, amount, source_key))


def test_new_order_is_pending_and_expires_after_its_lifetime(service):
    order = create(service)
    assert order.status is OrderStatus.PENDING and order.expires_at == NOW + LIFETIME


def test_creating_the_same_order_twice_returns_the_first_one(service, orders):
    assert create(service) == create(service)
    assert len(orders.orders) == 1


def test_the_same_source_with_a_different_amount_is_rejected(service):
    create(service)
    with pytest.raises(OrderSourceReusedError):
        create(service, amount=30_000)


def test_instructions_carry_the_amount_and_reference_of_the_order(service):
    order = create(service)
    instructions = asyncio.run(service.instructions(1, order.id))
    assert (instructions.amount, instructions.reference) == (20_000, order.reference)
    assert "VCB-0123456789" in instructions.qr_url


def test_instructions_of_someone_elses_order_are_not_found(service):
    order = create(service)
    with pytest.raises(OrderNotFoundError):
        asyncio.run(service.instructions(2, order.id))


def test_instructions_are_refused_once_the_order_is_no_longer_pending(service):
    order = create(service)
    asyncio.run(service.mark_paid(order.reference, 20_000))
    with pytest.raises(InvalidOrderStateError):
        asyncio.run(service.instructions(1, order.id))


def test_payment_marks_the_order_paid_and_books_bank_to_revenue(service, ledger):
    order = create(service)
    paid = asyncio.run(service.mark_paid(order.reference, 20_000))
    assert paid.status is OrderStatus.PAID
    (transfer,) = ledger.transfers.values()
    assert (transfer.kind, transfer.source, transfer.target, transfer.amount) == (
        TransferKind.PENALTY, BANK, REVENUE, 20_000)


def test_a_repeated_bank_notice_books_nothing_more(service, ledger):
    order = create(service)
    first = asyncio.run(service.mark_paid(order.reference, 20_000))
    assert asyncio.run(service.mark_paid(order.reference, 20_000)) == first
    assert len(ledger.transfers) == 1


def test_wrong_amount_is_refused_and_leaves_the_order_pending(service, orders, ledger):
    order = create(service)
    with pytest.raises(AmountMismatchError):
        asyncio.run(service.mark_paid(order.reference, 10_000))
    assert orders.orders[order.id].status is OrderStatus.PENDING and not ledger.transfers


def test_unknown_reference_is_not_found(service):
    with pytest.raises(OrderNotFoundError):
        asyncio.run(service.mark_paid("EV999", 20_000))


def test_an_expired_order_can_no_longer_be_paid(service, orders, ledger):
    order = create(service)
    orders.force_status(order.id, OrderStatus.EXPIRED)
    with pytest.raises(InvalidOrderStateError):
        asyncio.run(service.mark_paid(order.reference, 20_000))
    assert not ledger.transfers


def test_a_crash_between_booking_and_status_change_is_repaired_by_the_next_notice(service, orders, ledger):
    order = create(service)

    real = orders.change_status
    calls = []

    async def flaky(order_id, expected, new):
        calls.append(order_id)
        if len(calls) == 1:
            raise RuntimeError("process killed")
        return await real(order_id, expected, new)

    orders.change_status = flaky
    with pytest.raises(RuntimeError):
        asyncio.run(service.mark_paid(order.reference, 20_000))
    assert len(ledger.transfers) == 1 and orders.orders[order.id].status is OrderStatus.PENDING
    assert asyncio.run(service.mark_paid(order.reference, 20_000)).status is OrderStatus.PAID
    assert len(ledger.transfers) == 1


def test_a_concurrent_notice_that_wins_the_race_counts_as_success(service, orders):
    order = create(service)
    real = orders.change_status

    async def lose_race(order_id, expected, new):
        await real(order_id, expected, new)  # một lần báo khác đã đổi trạng thái trước
        return await real(order_id, expected, new)

    orders.change_status = lose_race
    assert asyncio.run(service.mark_paid(order.reference, 20_000)).status is OrderStatus.PAID


def test_expiry_marks_only_unpaid_overdue_orders(service, orders, clock):
    charge = TransferKind.CHARGE
    late, paid, fresh = (create(service, key, kind=charge) for key in "abc")
    asyncio.run(service.mark_paid(paid.reference, 20_000))
    clock.now = NOW + LIFETIME
    asyncio.run(service.create_order(1, charge, 20_000, "d"))  # tạo sau, hạn còn xa
    assert asyncio.run(service.expire_overdue()) == 2
    assert {o.id: o.status for o in orders.orders.values() if o.id in (late.id, paid.id, fresh.id)} == {
        late.id: OrderStatus.EXPIRED, paid.id: OrderStatus.PAID, fresh.id: OrderStatus.EXPIRED}
    assert asyncio.run(service.expire_overdue()) == 0


def test_list_mine_returns_only_my_orders(service):
    create(service, "a", user_id=1)
    create(service, "b", user_id=2)
    assert [o.source_key for o in asyncio.run(service.list_mine(1))] == ["a"]


def test_admin_confirmation_pays_the_order_with_its_own_amount_and_books_it_once(service, ledger):
    order = create(service, amount=35_000, kind=TransferKind.CHARGE)
    assert asyncio.run(service.confirm_manually(order.id)).status is OrderStatus.PAID
    assert asyncio.run(service.confirm_manually(order.id)).status is OrderStatus.PAID
    (transfer,) = ledger.transfers.values()
    assert (transfer.kind, transfer.amount) == (TransferKind.CHARGE, 35_000)


def test_admin_confirmation_of_an_unknown_or_expired_order_is_refused(service, orders):
    with pytest.raises(OrderNotFoundError):
        asyncio.run(service.confirm_manually(99))
    order = create(service)
    orders.force_status(order.id, OrderStatus.EXPIRED)
    with pytest.raises(InvalidOrderStateError):
        asyncio.run(service.confirm_manually(order.id))


def test_a_penalty_that_is_not_paid_counts_as_a_debt_until_it_is_paid(service, orders):
    penalty = create(service, "reservation:1", kind=TransferKind.PENALTY)
    assert asyncio.run(service.has_unpaid_penalty(1)) is True
    assert asyncio.run(service.has_unpaid_penalty(2)) is False
    orders.force_status(penalty.id, OrderStatus.EXPIRED)
    assert asyncio.run(service.has_unpaid_penalty(1)) is True  # quá hạn mà chưa trả vẫn còn nợ
    asyncio.run(service.mark_paid(create(service, "reservation:2").reference, 20_000))
    assert asyncio.run(service.has_unpaid_penalty(1)) is True  # đơn phạt đầu vẫn chưa trả
    orders.force_status(penalty.id, OrderStatus.PAID)
    assert asyncio.run(service.has_unpaid_penalty(1)) is False


def test_an_unpaid_charge_is_not_a_penalty_debt(service):
    create(service, "session:1", kind=TransferKind.CHARGE)
    assert asyncio.run(service.has_unpaid_penalty(1)) is False


def test_a_penalty_never_expires_so_it_can_always_be_paid_later(service, orders):
    penalty = create(service, "reservation:7", kind=TransferKind.PENALTY)
    clock_far_ahead = NOW + LIFETIME * 30
    service._clock = lambda: clock_far_ahead
    assert asyncio.run(service.expire_overdue()) == 0
    assert orders.orders[penalty.id].status is OrderStatus.PENDING
    assert asyncio.run(service.has_unpaid_penalty(1)) is True
    assert asyncio.run(service.mark_paid(penalty.reference, 20_000)).status is OrderStatus.PAID
    assert asyncio.run(service.has_unpaid_penalty(1)) is False
