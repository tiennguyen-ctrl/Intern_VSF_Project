from datetime import datetime
from typing import Protocol

import asyncpg

from app.modules.ledger.models import TransferKind
from app.modules.payment.errors import InvalidOrderStateError, OrderNotFoundError, OrderSourceReusedError
from app.modules.payment.models import NewPaymentOrder, OrderStatus, PaymentOrder


class PaymentOrderRepository(Protocol):
    async def add(self, request: NewPaymentOrder) -> PaymentOrder: ...
    async def get(self, user_id: int, order_id: int) -> PaymentOrder: ...
    async def get_by_reference(self, reference: str) -> PaymentOrder: ...
    async def get_by_id(self, order_id: int) -> PaymentOrder: ...
    async def list_for_user(self, user_id: int) -> list[PaymentOrder]: ...
    async def has_unpaid_penalty(self, user_id: int) -> bool: ...
    async def change_status(self, order_id: int, expected: OrderStatus, new: OrderStatus) -> PaymentOrder: ...
    async def list_overdue(self, now: datetime, kind: TransferKind) -> list[PaymentOrder]: ...


def _order(row: asyncpg.Record) -> PaymentOrder:
    return PaymentOrder(
        row["id"], row["user_id"], TransferKind(row["kind"]), row["amount_vnd"], row["source_key"],
        row["expires_at"], OrderStatus(row["status"]), row["reference"],
    )


class PostgresPaymentOrderRepository:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    # Thêm đơn mới (trạng thái 'pending'). Gửi lại cùng source_key -> trả lại đơn cũ, không tạo thêm;
    # nhưng cùng khóa mà nội dung khác -> OrderSourceReusedError.
    async def add(self, request: NewPaymentOrder) -> PaymentOrder:
        row = await self._pool.fetchrow(
            "INSERT INTO payment_orders (user_id, kind, amount_vnd, source_key, expires_at) "
            "VALUES ($1, $2, $3, $4, $5) ON CONFLICT (source_key) DO NOTHING RETURNING *",
            request.user_id, request.kind.value, request.amount, request.source_key, request.expires_at,
        )
        if row is not None:
            return _order(row)
        existing = _order(await self._pool.fetchrow(
            "SELECT * FROM payment_orders WHERE source_key = $1", request.source_key
        ))
        if not existing.matches(request):
            raise OrderSourceReusedError(request.source_key)
        return existing

    # Lấy đơn theo id và chủ đơn. Của người khác hoặc không có đều -> OrderNotFoundError.
    async def get(self, user_id: int, order_id: int) -> PaymentOrder:
        row = await self._pool.fetchrow(
            "SELECT * FROM payment_orders WHERE id = $1 AND user_id = $2", order_id, user_id
        )
        return self._found(row, order_id)

    # Lấy đơn theo nội dung chuyển khoản (ngân hàng báo về chỉ biết mã này, không biết người dùng).
    async def get_by_reference(self, reference: str) -> PaymentOrder:
        row = await self._pool.fetchrow("SELECT * FROM payment_orders WHERE reference = $1", reference)
        return self._found(row, reference)

    # Lấy đơn theo id, không xét chủ đơn; chỉ dành cho quản trị viên.
    async def get_by_id(self, order_id: int) -> PaymentOrder:
        row = await self._pool.fetchrow("SELECT * FROM payment_orders WHERE id = $1", order_id)
        return self._found(row, order_id)

    async def list_for_user(self, user_id: int) -> list[PaymentOrder]:
        rows = await self._pool.fetch("SELECT * FROM payment_orders WHERE user_id = $1 ORDER BY id DESC", user_id)
        return [_order(row) for row in rows]

    # Còn đơn phạt nào chưa trả không (đang chờ hoặc đã quá hạn mà chưa trả đều tính là còn nợ).
    async def has_unpaid_penalty(self, user_id: int) -> bool:
        return await self._pool.fetchval(
            "SELECT EXISTS (SELECT 1 FROM payment_orders WHERE user_id = $1 AND kind = $2 AND status <> $3)",
            user_id, TransferKind.PENALTY.value, OrderStatus.PAID.value,
        )

    # Đổi trạng thái chỉ khi đang đúng `expected`, kiểm tra và ghi trong một câu lệnh (nguyên tử):
    # hai lần báo "đã trả" song song thì chỉ một lần thắng, lần kia -> InvalidOrderStateError.
    async def change_status(self, order_id: int, expected: OrderStatus, new: OrderStatus) -> PaymentOrder:
        row = await self._pool.fetchrow(
            "UPDATE payment_orders SET status = $3 WHERE id = $1 AND status = $2 RETURNING *",
            order_id, expected.value, new.value,
        )
        if row is None:
            raise InvalidOrderStateError(order_id)
        return _order(row)

    # Đơn loại `kind` còn chờ nhưng đã quá hạn thanh toán; tác vụ định kỳ chuyển chúng sang 'expired'.
    async def list_overdue(self, now: datetime, kind: TransferKind) -> list[PaymentOrder]:
        rows = await self._pool.fetch(
            "SELECT * FROM payment_orders WHERE status = $1 AND kind = $3 AND expires_at <= $2 ORDER BY id",
            OrderStatus.PENDING.value, now, kind.value,
        )
        return [_order(row) for row in rows]

    @staticmethod
    def _found(row: asyncpg.Record | None, key) -> PaymentOrder:
        if row is None:
            raise OrderNotFoundError(key)
        return _order(row)
