import dataclasses
from datetime import datetime

from app.modules.ledger.models import TransferKind
from app.modules.payment.errors import InvalidOrderStateError, OrderNotFoundError, OrderSourceReusedError
from app.modules.payment.models import NewPaymentOrder, OrderStatus, PaymentOrder


class InMemoryPaymentOrderRepository:
    def __init__(self) -> None:
        self.orders: dict[int, PaymentOrder] = {}

    async def add(self, request: NewPaymentOrder) -> PaymentOrder:
        for existing in self.orders.values():
            if existing.source_key == request.source_key:
                if not existing.matches(request):
                    raise OrderSourceReusedError(request.source_key)
                return existing
        order_id = len(self.orders) + 1
        order = PaymentOrder(
            order_id, request.user_id, request.kind, request.amount, request.source_key,
            request.expires_at, OrderStatus.PENDING, f"EV{order_id}",
        )
        self.orders[order_id] = order
        return order

    async def get(self, user_id: int, order_id: int) -> PaymentOrder:
        order = self.orders.get(order_id)
        if order is None or order.user_id != user_id:
            raise OrderNotFoundError(order_id)
        return order

    async def get_by_reference(self, reference: str) -> PaymentOrder:
        for order in self.orders.values():
            if order.reference == reference:
                return order
        raise OrderNotFoundError(reference)

    async def get_by_id(self, order_id: int) -> PaymentOrder:
        try:
            return self.orders[order_id]
        except KeyError as error:
            raise OrderNotFoundError(order_id) from error

    async def list_for_user(self, user_id: int) -> list[PaymentOrder]:
        return sorted((o for o in self.orders.values() if o.user_id == user_id), key=lambda o: o.id, reverse=True)

    async def has_unpaid_penalty(self, user_id: int) -> bool:
        return any(
            o.user_id == user_id and o.kind is TransferKind.PENALTY and o.status is not OrderStatus.PAID
            for o in self.orders.values()
        )

    async def change_status(self, order_id: int, expected: OrderStatus, new: OrderStatus) -> PaymentOrder:
        order = self.orders.get(order_id)
        if order is None or order.status is not expected:
            raise InvalidOrderStateError(order_id)
        return self.force_status(order_id, new)

    def force_status(self, order_id: int, status: OrderStatus) -> PaymentOrder:
        """Chỉ dùng trong test để dựng sẵn trạng thái, bỏ qua kiểm tra chuyển trạng thái."""
        updated = dataclasses.replace(self.orders[order_id], status=status)
        self.orders[order_id] = updated
        return updated

    async def list_overdue(self, now: datetime, kind: TransferKind) -> list[PaymentOrder]:
        return sorted(
            (
                o for o in self.orders.values()
                if o.status is OrderStatus.PENDING and o.kind is kind and o.expires_at <= now
            ),
            key=lambda o: o.id,
        )
