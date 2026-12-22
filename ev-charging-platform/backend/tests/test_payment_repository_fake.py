import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from app.modules.ledger.models import TransferKind
from app.modules.payment.errors import InvalidOrderStateError, OrderNotFoundError, OrderSourceReusedError
from app.modules.payment.models import NewPaymentOrder, OrderStatus
from tests.fakes import InMemoryPaymentOrderRepository

NOW = datetime(2026, 12, 22, 8, tzinfo=UTC)


def request(source_key="reservation:1", amount=10_000, expires_at=NOW + timedelta(hours=1)):
    return NewPaymentOrder(1, TransferKind.PENALTY, amount, source_key, expires_at)


def test_fake_behaves_like_the_real_repository():
    repo = InMemoryPaymentOrderRepository()
    first = asyncio.run(repo.add(request()))
    assert asyncio.run(repo.add(request())) == first
    with pytest.raises(OrderSourceReusedError):
        asyncio.run(repo.add(request(amount=1)))
    assert asyncio.run(repo.get_by_reference(first.reference)) == first
    with pytest.raises(OrderNotFoundError):
        asyncio.run(repo.get(2, first.id))
    asyncio.run(repo.change_status(first.id, OrderStatus.PENDING, OrderStatus.PAID))
    with pytest.raises(InvalidOrderStateError):
        asyncio.run(repo.change_status(first.id, OrderStatus.PENDING, OrderStatus.PAID))


def test_overdue_lists_only_pending_orders_past_their_deadline():
    repo = InMemoryPaymentOrderRepository()
    late = asyncio.run(repo.add(request("a", expires_at=NOW - timedelta(minutes=1))))
    asyncio.run(repo.add(request("b")))
    assert [o.id for o in asyncio.run(repo.list_overdue(NOW, TransferKind.PENALTY))] == [late.id]
    assert asyncio.run(repo.list_overdue(NOW, TransferKind.CHARGE)) == []  # chỉ lấy đúng loại được hỏi
    asyncio.run(repo.change_status(late.id, OrderStatus.PENDING, OrderStatus.EXPIRED))
    assert asyncio.run(repo.list_overdue(NOW, TransferKind.PENALTY)) == []
